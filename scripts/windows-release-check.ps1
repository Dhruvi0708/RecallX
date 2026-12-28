param(
  [ValidateSet('diagnose','tests','build','health','smoke','package','transcription-package','install-cycle','audit','models','dev')]
  [string]$Task = 'diagnose',
  [string[]]$Image = @(),
  [string[]]$Pair = @(),
  [string]$OllamaModel,
  [string]$Audio,
  [string]$Reference,
  [Nullable[double]]$ExpectedFirstStart,
  [string]$InstallerPath
)

$ErrorActionPreference = 'Stop'
$repositoryRoot = (Resolve-Path (Join-Path $PSScriptRoot '..')).Path
Push-Location $repositoryRoot
try {
  function Invoke-Checked([string]$Name, [scriptblock]$Command) {
    Write-Host "`n=== $Name ==="
    & $Command
    if ($LASTEXITCODE -ne 0) { throw "$Name failed with exit code $LASTEXITCODE." }
  }

  function Test-BackendHealth {
    Write-Host "`n=== Isolated local API health check ==="
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
    $listener.Start(); $port = ([Net.IPEndPoint]$listener.LocalEndpoint).Port; $listener.Stop()
    $data = Join-Path $env:TEMP ("recallx-api-check-" + [guid]::NewGuid().ToString('N'))
    New-Item -ItemType Directory -Path $data | Out-Null
    $tokenBytes = New-Object byte[] 32
    $generator = [Security.Cryptography.RNGCryptoServiceProvider]::new()
    try { $generator.GetBytes($tokenBytes) } finally { $generator.Dispose() }
    $token = ([BitConverter]::ToString($tokenBytes)).Replace('-','').ToLowerInvariant()
    $oldToken = $env:RECALLX_API_TOKEN; $oldData = $env:RECALLX_DATA_DIR
    $env:RECALLX_API_TOKEN = $token; $env:RECALLX_DATA_DIR = $data
    $python = Join-Path $repositoryRoot 'backend/.venv/Scripts/python.exe'
    $stdout = Join-Path $data 'api.stdout.txt'; $stderr = Join-Path $data 'api.stderr.txt'
    if (-not (Test-Path $python)) { throw 'backend/.venv is missing. See docs/DEVELOPER_SETUP.md.' }
    $server = $null
    try {
      $server = Start-Process -FilePath $python -ArgumentList @('-m','uvicorn','recallx_api.main:app','--host','127.0.0.1','--port',[string]$port,'--log-level','error') -WorkingDirectory (Join-Path $repositoryRoot 'backend') -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdout -RedirectStandardError $stderr
      $healthy = $false
      for ($attempt=0; $attempt -lt 40; $attempt++) {
        if ($server.HasExited) { break }
        try {
          $response = Invoke-RestMethod -Uri "http://127.0.0.1:$port/api/health" -Headers @{ Authorization = "Bearer $token" } -TimeoutSec 2
          if ($response.status -eq 'ok') { $healthy = $true; break }
        } catch { Start-Sleep -Milliseconds 250 }
      }
      if (-not $healthy) {
        if (Test-Path $stderr) { Get-Content $stderr | Write-Host }
        throw 'The isolated API health endpoint did not return status=ok.'
      }
      Write-Host "PASS: authenticated loopback health endpoint returned $($response.status) on a temporary database."
    } finally {
      if ($server -and -not $server.HasExited) { Stop-Process -Id $server.Id -Force -ErrorAction SilentlyContinue }
      if ($null -eq $oldToken) { Remove-Item Env:RECALLX_API_TOKEN -ErrorAction SilentlyContinue } else { $env:RECALLX_API_TOKEN=$oldToken }
      if ($null -eq $oldData) { Remove-Item Env:RECALLX_DATA_DIR -ErrorAction SilentlyContinue } else { $env:RECALLX_DATA_DIR=$oldData }
      $tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
      $resolvedData = [IO.Path]::GetFullPath($data)
      if ($resolvedData.StartsWith($tempRoot, [StringComparison]::OrdinalIgnoreCase) -and (Split-Path -Leaf $resolvedData).StartsWith('recallx-api-check-', [StringComparison]::Ordinal)) {
        Remove-Item -LiteralPath $resolvedData -Recurse -Force -ErrorAction SilentlyContinue
      }
    }
  }

  switch ($Task) {
    'diagnose' { Invoke-Checked 'Electron startup diagnostics' { & powershell.exe -NoProfile -ExecutionPolicy Bypass -File (Join-Path $PSScriptRoot 'diagnose-electron-startup.ps1') } }
    'tests' {
      Invoke-Checked 'Complete automated suites' { npm run test:all }
      Invoke-Checked 'Python syntax compilation' { backend\.venv\Scripts\python.exe -m compileall -q backend\recallx_api }
      Invoke-Checked 'Electron syntax' { node --check electron/main.cjs }
      Invoke-Checked 'Preload syntax' { node --check electron/preload.cjs }
      Invoke-Checked 'Patch whitespace' { git diff --check }
      Test-BackendHealth
    }
    'build' { Invoke-Checked 'Production build' { npm run build } }
    'health' { Test-BackendHealth }
    'smoke' {
      $env:RECALLX_SMOKE_ARTIFACTS_ROOT = Join-Path $repositoryRoot 'release/smoke-diagnostics'
      try { Invoke-Checked 'Packaged RecallX/API smoke test' { node scripts/smoke-packaged.cjs } }
      finally { Remove-Item Env:RECALLX_SMOKE_ARTIFACTS_ROOT -ErrorAction SilentlyContinue }
    }
    'package' { Invoke-Checked 'Windows x64 installer and packaged smoke test' { npm run package:win } }
    'transcription-package' { Invoke-Checked 'Windows x64 installer with optional transcription runtime' { npm run package:win:transcription } }
    'install-cycle' {
      $version = (Get-Content -LiteralPath (Join-Path $repositoryRoot 'package.json') -Raw | ConvertFrom-Json).version
      $installer = if ($InstallerPath) { (Resolve-Path -LiteralPath $InstallerPath).Path } else {
        Join-Path $repositoryRoot "release/RecallX-${version}-Windows-x64.exe"
      }
      if (-not (Test-Path $installer -PathType Leaf)) { throw 'Build the standard Windows installer first with -Task package.' }
      $cycleRoot = Join-Path ([IO.Path]::GetFullPath([IO.Path]::GetTempPath())) ('recallx-install-cycle-' + [guid]::NewGuid().ToString('N'))
      if ($cycleRoot -match '\s') { throw 'The temporary path contains spaces, which prevents safe NSIS /D parsing. Set TEMP to a private path without spaces and retry.' }
      $installDirectory = Join-Path $cycleRoot 'app'
      $testData = Join-Path $cycleRoot 'user-data'
      $smokeArtifacts = Join-Path $cycleRoot 'smoke'
      New-Item -ItemType Directory -Path $testData -Force | Out-Null
      $dataMarker = Join-Path $testData 'retention-marker.txt'
      Set-Content -LiteralPath $dataMarker -Value 'temporary RecallX install-cycle marker'
      $smokeExeOld = $env:RECALLX_SMOKE_EXECUTABLE; $smokeDataOld = $env:RECALLX_SMOKE_DATA_DIRECTORY; $smokeRootOld = $env:RECALLX_SMOKE_ARTIFACTS_ROOT
      $success = $false
      try {
        $installResult = Start-Process -FilePath $installer -ArgumentList @('/S',"/D=$installDirectory") -PassThru -Wait -WindowStyle Hidden
        if ($installResult.ExitCode -ne 0) { throw "Installer exited with code $($installResult.ExitCode)." }
        $installedExe = Join-Path $installDirectory 'RecallX.exe'
        if (-not (Test-Path $installedExe -PathType Leaf)) { throw 'Installer exited successfully but RecallX.exe was not found in the selected temporary folder.' }
        Write-Host 'PASS: per-user installer installed the app into a temporary directory.'
        $env:RECALLX_SMOKE_EXECUTABLE = $installedExe; $env:RECALLX_SMOKE_DATA_DIRECTORY = $testData; $env:RECALLX_SMOKE_ARTIFACTS_ROOT = $smokeArtifacts
        Invoke-Checked 'Installed first-launch, bundled API health, and renderer smoke' { node scripts/smoke-packaged.cjs }
        if (-not (Test-Path $dataMarker)) { throw 'The first launch modified or removed the disposable user-data marker.' }
        $upgradeResult = Start-Process -FilePath $installer -ArgumentList @('/S',"/D=$installDirectory") -PassThru -Wait -WindowStyle Hidden
        if ($upgradeResult.ExitCode -ne 0 -or -not (Test-Path $installedExe)) { throw 'Silent in-place upgrade did not leave a runnable application executable.' }
        Write-Host 'PASS: in-place same-version repair/upgrade retained installed files.'
        Invoke-Checked 'Post-upgrade restart and API health smoke' { node scripts/smoke-packaged.cjs }
        if (-not (Test-Path $dataMarker)) { throw 'Upgrade modified or removed the disposable user-data marker.' }
        $uninstaller = Get-ChildItem -LiteralPath $installDirectory -Filter '*unins*.exe' -File | Select-Object -First 1
        if (-not $uninstaller) { $uninstaller = Get-ChildItem -LiteralPath $installDirectory -Filter '*uninstall*.exe' -File | Select-Object -First 1 }
        if (-not $uninstaller) { throw 'NSIS uninstaller was not found in the temporary installation.' }
        $uninstallResult = Start-Process -FilePath $uninstaller.FullName -ArgumentList '/S' -PassThru -Wait -WindowStyle Hidden
        if ($uninstallResult.ExitCode -ne 0) { throw "Uninstaller exited with code $($uninstallResult.ExitCode)." }
        if (Test-Path $installedExe) { throw 'Uninstaller left RecallX program files behind.' }
        if (-not (Test-Path $dataMarker)) { throw 'Uninstall removed the separate disposable user-data marker.' }
        Write-Host 'PASS: uninstall removed the application and preserved the separate user-data marker.'
        $success = $true
      } finally {
        if ($null -eq $smokeExeOld) { Remove-Item Env:RECALLX_SMOKE_EXECUTABLE -ErrorAction SilentlyContinue } else { $env:RECALLX_SMOKE_EXECUTABLE = $smokeExeOld }
        if ($null -eq $smokeDataOld) { Remove-Item Env:RECALLX_SMOKE_DATA_DIRECTORY -ErrorAction SilentlyContinue } else { $env:RECALLX_SMOKE_DATA_DIRECTORY = $smokeDataOld }
        if ($null -eq $smokeRootOld) { Remove-Item Env:RECALLX_SMOKE_ARTIFACTS_ROOT -ErrorAction SilentlyContinue } else { $env:RECALLX_SMOKE_ARTIFACTS_ROOT = $smokeRootOld }
        $resolvedRoot = [IO.Path]::GetFullPath($cycleRoot); $tempRoot = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
        if ($success -and $resolvedRoot.StartsWith($tempRoot,[StringComparison]::OrdinalIgnoreCase) -and (Split-Path -Leaf $resolvedRoot).StartsWith('recallx-install-cycle-',[StringComparison]::Ordinal)) {
          Remove-Item -LiteralPath $resolvedRoot -Recurse -Force
        } elseif (Test-Path $resolvedRoot) { Write-Host "Test files retained for inspection at $resolvedRoot" }
      }
    }
    'audit' {
      Invoke-Checked 'npm production dependency audit' { npm audit --omit=dev --audit-level=high }
      Invoke-Checked 'Python base dependency audit (requires pip-audit installed)' { backend\.venv\Scripts\python.exe -m pip_audit -r backend\requirements.txt }
      Invoke-Checked 'Python transcription dependency audit (optional build)' { backend\.venv\Scripts\python.exe -m pip_audit -r backend\requirements-transcription.txt }
      Invoke-Checked 'Third-party package inventory' { npm run licenses:inventory }
    }
    'models' {
      if (-not $Image.Count -and -not $Pair.Count -and -not $Audio -and -not $OllamaModel) { throw 'Supply explicit labeled fixtures with -Image, -Pair, -Audio, and/or an already-installed -OllamaModel. This check never downloads a model.' }
      $modelArgs = @('scripts/verify-local-models.py')
      foreach ($path in $Image) { $modelArgs += @('--image',$path) }
      foreach ($case in $Pair) { $modelArgs += @('--pair',$case) }
      if ($Audio) { $modelArgs += @('--audio',$Audio) }
      if ($OllamaModel) { $modelArgs += @('--ollama-model',$OllamaModel) }
      if ($Reference) { $modelArgs += @('--reference',$Reference) }
      if ($null -ne $ExpectedFirstStart) { $modelArgs += @('--expected-first-start',[string]$ExpectedFirstStart) }
      Invoke-Checked 'Offline real CLIP / faster-whisper / Ollama inference' { backend\.venv\Scripts\python.exe @modelArgs }
      Write-Host 'Ask Your Files scope, citations, cancellation, saved-project conversations and prompt-injection cases still require the manual acceptance steps in docs/WINDOWS_MANUAL_TEST_GUIDE.md.'
    }
    'dev' { Invoke-Checked 'Interactive development desktop' { npm run electron:dev } }
  }
  Write-Host "`nTask '$Task' finished successfully. Manual UI acceptance is tracked separately in docs/WINDOWS_MANUAL_TEST_GUIDE.md."
} catch {
  Write-Error $_
  exit 1
} finally { Pop-Location }
