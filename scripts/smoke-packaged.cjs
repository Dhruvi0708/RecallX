const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')
const net = require('node:net')

const root = path.resolve(__dirname, '..')
const release = path.join(root, 'release')
const defaultExecutable = process.platform === 'win32'
  ? path.join(release, 'win-unpacked', 'RecallX.exe')
  : process.platform === 'darwin'
    ? findFile(release, file => file.endsWith(`${path.sep}Contents${path.sep}MacOS${path.sep}RecallX`))
    : findFile(release, file => file.endsWith(`${path.sep}linux-unpacked${path.sep}RecallX`))
const executable = process.env.RECALLX_SMOKE_EXECUTABLE
  ? path.resolve(process.env.RECALLX_SMOKE_EXECUTABLE)
  : defaultExecutable

runSmokeTest().catch(error => { console.error(error); process.exitCode = 1 })

async function runSmokeTest() {
  if (!executable || !fs.existsSync(executable)) throw new Error(`Packaged RecallX app was not found under ${release}.`)
  const artifactRoot = path.resolve(process.env.RECALLX_SMOKE_ARTIFACTS_ROOT || os.tmpdir())
  fs.mkdirSync(artifactRoot, { recursive: true })
  const temporaryDirectory = fs.mkdtempSync(path.join(artifactRoot, 'recallx-smoke-'))
  const dataDirectory = process.env.RECALLX_SMOKE_DATA_DIRECTORY
    ? path.resolve(process.env.RECALLX_SMOKE_DATA_DIRECTORY)
    : temporaryDirectory
  fs.mkdirSync(dataDirectory, { recursive: true })
  const smokeLog = path.join(temporaryDirectory, 'smoke.log')
  const profile = path.join(temporaryDirectory, 'renderer-profile')
  fs.mkdirSync(profile)
  const port = await choosePort()
  const args = process.platform === 'linux' ? ['-a', executable, '--smoke-test', '--enable-logging=stderr'] : ['--smoke-test', '--enable-logging=stderr']
  const command = process.platform === 'linux' ? 'xvfb-run' : executable
  const started = performance.now()
  const result = spawnSync(command, args, { cwd: root, encoding: 'utf8', timeout: 180000, env: { ...process.env, RECALLX_DATA_DIR: dataDirectory, RECALLX_API_PORT: String(port), RECALLX_SMOKE_LOG: smokeLog, RECALLX_SMOKE_PROFILE: profile } })
  const elapsed = (performance.now() - started) / 1000
  const log = fs.existsSync(smokeLog) ? fs.readFileSync(smokeLog, 'utf8') : ''
  const failed = Boolean(result.error) || result.status !== 0 || !log.includes('API OK') || !log.includes('UI OK')
  const resolvedTemporary = fs.realpathSync(temporaryDirectory)
  if (path.dirname(resolvedTemporary) !== fs.realpathSync(artifactRoot) || !path.basename(resolvedTemporary).startsWith('recallx-smoke-')) throw new Error('Refusing to remove an unexpected smoke-test directory.')
  if (failed) {
    process.stderr.write(`Smoke-test artifacts retained at: ${temporaryDirectory}\n`)
    throw new Error(`Packaged startup check failed (${result.error?.message || result.status}; signal=${result.signal || 'none'}).\n${log || 'No main-process smoke log was created; Electron exited before loading electron/main.cjs.'}\n${result.stdout || ''}\n${result.stderr || ''}`)
  }
  fs.rmSync(temporaryDirectory, { recursive: true, force: true })
  process.stdout.write(`${log}Packaged launch, renderer checks and exit passed in ${elapsed.toFixed(2)} s.\n`)
}

function choosePort() {
  return new Promise((resolve, reject) => {
    const server = net.createServer()
    server.once('error', reject)
    server.listen(0, '127.0.0.1', () => {
      const address = server.address()
      server.close(error => error ? reject(error) : resolve(address.port))
    })
  })
}

function findFile(directory, predicate) {
  if (!fs.existsSync(directory)) return null
  const stack = [directory]
  while (stack.length) {
    const current = stack.pop()
    for (const entry of fs.readdirSync(current, { withFileTypes: true })) {
      const candidate = path.join(current, entry.name)
      if (entry.isDirectory()) stack.push(candidate)
      else if (predicate(candidate)) return candidate
    }
  }
  return null
}
