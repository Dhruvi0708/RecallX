param(
  [string]$RepositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path,
  [string]$OutputDirectory = (Join-Path (Join-Path (Resolve-Path (Join-Path $PSScriptRoot '..')).Path 'release') ("electron-diagnostics-" + (Get-Date -Format 'yyyyMMdd-HHmmss')))
)

$ErrorActionPreference = 'Stop'
$script:ProbeStatuses = @{}
$script:PackageSmokeExit = $null
New-Item -ItemType Directory -Path $OutputDirectory -Force | Out-Null
$report = Join-Path $OutputDirectory 'diagnostics.txt'
Start-Transcript -Path $report -Force | Out-Null

function Write-Section([string]$Name) { Write-Host "`n=== $Name ===" }
function Get-ExitHex([int]$Code) { $unsigned = [BitConverter]::ToUInt32([BitConverter]::GetBytes($Code), 0); return ('0x{0:X8}' -f $unsigned) }
function Get-PeMachine([string]$Path) {
  try {
    $stream = [IO.File]::OpenRead($Path)
    try {
      $reader = [IO.BinaryReader]::new($stream)
      $stream.Position = 0x3c; $offset = $reader.ReadInt32()
      $stream.Position = $offset
      if ($reader.ReadUInt32() -ne 0x00004550) { return 'Invalid PE signature' }
      switch ($reader.ReadUInt16()) { 0x8664 { 'x64' } 0xaa64 { 'ARM64' } 0x014c { 'x86' } default { 'Unknown' } }
    } finally { $stream.Dispose() }
  } catch { "Unavailable: $($_.Exception.GetType().Name)" }
}
function Write-ExecutableInfo([string]$Path) {
  if (-not (Test-Path -LiteralPath $Path -PathType Leaf)) { Write-Host "Missing: $Path"; return }
  $item = Get-Item -LiteralPath $Path
  $signature = Get-AuthenticodeSignature -LiteralPath $Path
  $hash = Get-FileHash -LiteralPath $Path -Algorithm SHA256
  Write-Host ("Path={0}; Bytes={1}; SHA256={2}; PE={3}; Version={4}; Signature={5}" -f $item.Name,$item.Length,$hash.Hash,(Get-PeMachine $Path),$item.VersionInfo.FileVersion,$signature.Status)
}
function Invoke-BoundedProcess([string]$Path, [string[]]$Arguments, [string]$Name, [int]$TimeoutSeconds = 45) {
  $stdout = Join-Path $OutputDirectory "$Name.stdout.txt"
  $stderr = Join-Path $OutputDirectory "$Name.stderr.txt"
  try {
    $probe = @'
const { spawnSync } = require('node:child_process')
const path = require('node:path')
const exe = process.argv[1]
const args = process.argv.slice(2)
const r = spawnSync(exe, args, { encoding: 'utf8', timeout: Number(process.env.RECALLX_DIAG_TIMEOUT || 45000), windowsHide: true })
const safe = value => String(value || '').replace(/C:\\Users\\[^\\\r\n]+/gi, '<USERPROFILE>').slice(0, 3000)
console.log(JSON.stringify({ status: r.status == null ? null : r.status >>> 0, signal: r.signal, error: r.error && r.error.code, stdout: safe(r.stdout), stderr: safe(r.stderr) }))
'@
    $oldTimeout = $env:RECALLX_DIAG_TIMEOUT
    $env:RECALLX_DIAG_TIMEOUT = [string]($TimeoutSeconds * 1000)
    $resultText = & node -e $probe $Path @Arguments
    if ($null -eq $oldTimeout) { Remove-Item Env:RECALLX_DIAG_TIMEOUT -ErrorAction SilentlyContinue } else { $env:RECALLX_DIAG_TIMEOUT = $oldTimeout }
    $result = ($resultText -join "`n") | ConvertFrom-Json
    $script:ProbeStatuses[$Name] = $result.status
    [IO.File]::WriteAllText($stdout, [string]$result.stdout)
    [IO.File]::WriteAllText($stderr, [string]$result.stderr)
    if ($null -eq $result.status) { Write-Host "$Name did not exit normally; error=$($result.error); signal=$($result.signal)" }
    else { Write-Host ("{0}: exit={1} ({2}); stdout={3}; stderr={4}" -f $Name,$result.status,('0x{0:X8}' -f [long]$result.status),$stdout,$stderr) }
    if ($result.stdout) { Write-Host $result.stdout }
    if ($result.stderr) { Write-Host $result.stderr }
  } catch { Write-Host "$Name could not start: $($_.Exception.GetType().Name)" }
}

try {
  Push-Location $RepositoryRoot
  Write-Section 'Host and runtime'
  Write-Host "Collected=$(Get-Date -Format o)"
  Write-Host "OS=$([Runtime.InteropServices.RuntimeInformation]::OSDescription)"
  Write-Host "OSArchitecture=$([Runtime.InteropServices.RuntimeInformation]::OSArchitecture); ProcessArchitecture=$([Runtime.InteropServices.RuntimeInformation]::ProcessArchitecture)"
  try {
    $osInfo = Get-CimInstance Win32_OperatingSystem -ErrorAction Stop
    Write-Host "WindowsProduct=$($osInfo.Caption); Build=$($osInfo.BuildNumber); OSArchitecture=$($osInfo.OSArchitecture)"
  } catch { Write-Host "Windows product caption unavailable: $($_.Exception.GetType().Name)" }
  try {
    $appContainer = [Security.Principal.WindowsIdentity]::GetCurrent().Groups | Where-Object { $_.Value -like 'S-1-15-2-*' } | Select-Object -First 1
    Write-Host "AppContainerTokenGroupPresent=$([bool]$appContainer); LocalAppDataRedirected=$($env:LOCALAPPDATA -match '\\Packages\\[^\\]+\\AC\\#!sandbox\.')"
  } catch { Write-Host "Process token restrictions unavailable: $($_.Exception.GetType().Name)" }
  Write-Host "PowerShell=$($PSVersionTable.PSVersion); Node=$(& node --version 2>$null); npm=$(& npm --version 2>$null)"
  try { npm ls electron electron-builder --depth=0 2>&1 | ForEach-Object { Write-Host $_ } } catch { Write-Host "npm dependency listing unavailable: $($_.Exception.GetType().Name)" }

  Write-Section 'Electron and packaged executable integrity'
  $runtime = Join-Path $RepositoryRoot 'node_modules/electron/dist/electron.exe'
  $packaged = Join-Path $RepositoryRoot 'release/win-unpacked/RecallX.exe'
  Write-ExecutableInfo $runtime
  Write-ExecutableInfo $packaged
  if (Test-Path $runtime) { Invoke-BoundedProcess $runtime @('--version') 'electron-version' 20 }

  Write-Section 'Minimal Electron application (no RecallX JavaScript)'
  if (Test-Path $runtime) {
    $minimal = Join-Path $OutputDirectory 'minimal-app'
    New-Item -ItemType Directory -Path $minimal -Force | Out-Null
    $marker = Join-Path $minimal 'ready.marker'
    $utf8 = [Text.UTF8Encoding]::new($false)
    [IO.File]::WriteAllText((Join-Path $minimal 'package.json'), '{"name":"recallx-startup-diagnostic","version":"1.0.0","main":"main.cjs"}', $utf8)
    [IO.File]::WriteAllText((Join-Path $minimal 'main.cjs'), "const {app}=require('electron');app.whenReady().then(()=>{require('fs').writeFileSync(process.env.RECALLX_DIAGNOSTIC_MARKER,'ready');app.quit()})", $utf8)
    $env:RECALLX_DIAGNOSTIC_MARKER = $marker
    Invoke-BoundedProcess $runtime @('--enable-logging=stderr', ('"{0}"' -f $minimal)) 'electron-minimal-app' 30
    Remove-Item Env:RECALLX_DIAGNOSTIC_MARKER -ErrorAction SilentlyContinue
    Write-Host "Minimal app reached JavaScript marker=$([IO.File]::Exists($marker))"
  }

  Write-Section 'Packaged RecallX startup and API health'
  $env:RECALLX_SMOKE_ARTIFACTS_ROOT = $OutputDirectory
  $savedActionPreference = $ErrorActionPreference
  $ErrorActionPreference = 'Continue'
  & node (Join-Path $RepositoryRoot 'scripts/smoke-packaged.cjs') 2>&1 | ForEach-Object { Write-Host $_ }
  $script:PackageSmokeExit = $LASTEXITCODE
  Write-Host "PackagedSmokeExit=$script:PackageSmokeExit"
  $ErrorActionPreference = $savedActionPreference
  Remove-Item Env:RECALLX_SMOKE_ARTIFACTS_ROOT -ErrorAction SilentlyContinue

  Write-Section 'Windows crash evidence (metadata only)'
  try {
    $events = Get-WinEvent -FilterHashtable @{ LogName='Application'; StartTime=(Get-Date).AddDays(-7) } -MaxEvents 500 -ErrorAction Stop |
      Where-Object { $_.ProviderName -in @('Application Error','Windows Error Reporting') -and $_.Message -match '(?i)RecallX|Electron' } |
      Select-Object -First 20 TimeCreated,ProviderName,Id,LevelDisplayName
    if ($events) { $events | Format-Table -AutoSize | Out-String | Write-Host } else { Write-Host 'No matching Application Error/WER event metadata found.' }
  } catch { Write-Host "Application event log unavailable: $($_.Exception.GetType().Name) (no full event message was collected)." }
  foreach ($root in @((Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/WER/ReportArchive'),(Join-Path $env:LOCALAPPDATA 'Microsoft/Windows/WER/ReportQueue'))) {
    try {
      Get-ChildItem -LiteralPath $root -Directory -ErrorAction Stop | Where-Object { $_.Name -match '(?i)RecallX|Electron' } | Select-Object -First 20 @{n='ReportName';e={$_.Name}},LastWriteTime | Format-Table -AutoSize | Out-String | Write-Host
    } catch { Write-Host "WER folder unavailable: $($_.Exception.GetType().Name)" }
  }

  Write-Section 'Security software status (read-only, best effort)'
  try { $defender = Get-MpComputerStatus -ErrorAction Stop; Write-Host "DefenderEnabled=$($defender.AMServiceEnabled); RealTimeProtection=$($defender.RealTimeProtectionEnabled); AntivirusSignatureVersion=$($defender.AntivirusSignatureVersion)" }
  catch { Write-Host "Defender status unavailable: $($_.Exception.GetType().Name)" }
  Write-Host "No security settings, firewall rules, or Defender exclusions were changed."

  Write-Section 'Interpretation'
  $electronVersionPassed = $script:ProbeStatuses['electron-version'] -eq 0
  $minimalPassed = $script:ProbeStatuses['electron-minimal-app'] -eq 0
  if ($electronVersionPassed -and $minimalPassed -and $script:PackageSmokeExit -eq 0) {
    Write-Host 'Electron runtime, minimal Electron app, and packaged RecallX startup all passed in this environment. Earlier 0x80000003 failures were isolated to the managed execution sandbox; they did not reproduce in the unsandboxed Windows diagnostic run.'
  } elseif (-not $electronVersionPassed -and -not $minimalPassed -and $script:ProbeStatuses['electron-version'] -eq 2147483651 -and $script:ProbeStatuses['electron-minimal-app'] -eq 2147483651) {
    Write-Host 'Both probes exited with 0x80000003 (STATUS_BREAKPOINT) before RecallX application JavaScript. Compare on a normal Windows desktop outside a managed/sandboxed session and inspect matching Windows event metadata.'
  } else {
    Write-Host 'One or more runtime, minimal-app, or packaged-startup probes failed. Use the per-probe exit codes and captured stdout/stderr above to isolate the failing stage.'
  }
  Write-Host "OutputDirectory=$OutputDirectory"
} finally {
  Pop-Location
  Stop-Transcript | Out-Null
  if (Test-Path -LiteralPath $report) {
    $transcriptText = [IO.File]::ReadAllText($report)
    $transcriptText = [regex]::Replace($transcriptText, '(?m)^(Username|RunAs User|Machine|Host Application|Process ID):.*$', '$1: [redacted]')
    [IO.File]::WriteAllText($report, $transcriptText)
  }
}
