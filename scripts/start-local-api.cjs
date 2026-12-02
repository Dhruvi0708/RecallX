const { spawn } = require('node:child_process')
const { randomBytes } = require('node:crypto')
const fs = require('node:fs')
const os = require('node:os')
const path = require('node:path')

const root = path.resolve(__dirname, '..')
const backend = path.join(root, 'backend')
const python = process.env.RECALLX_PYTHON || path.join(
  backend,
  '.venv',
  process.platform === 'win32' ? 'Scripts' : 'bin',
  process.platform === 'win32' ? 'python.exe' : 'python',
)

if (!fs.existsSync(python)) {
  console.error('RecallX Python environment is missing. Create backend/.venv and install backend/requirements.txt first.')
  process.exit(1)
}

const dataRoot = process.env.LOCALAPPDATA || path.join(os.homedir(), '.local', 'share')
const dataDirectory = path.join(dataRoot, 'RecallX')
const tokenPath = path.join(dataDirectory, 'local-api.token')
const apiToken = randomBytes(32).toString('hex')
fs.mkdirSync(dataDirectory, { recursive: true })
fs.writeFileSync(tokenPath, apiToken, { encoding: 'utf8', mode: 0o600 })

const server = spawn(python, [
  '-m', 'uvicorn', 'recallx_api.main:app', '--host', '127.0.0.1', '--port', '8765',
], {
  cwd: backend,
  stdio: 'inherit',
  windowsHide: true,
  env: { ...process.env, RECALLX_API_TOKEN: apiToken },
})

process.on('exit', () => {
  try {
    if (fs.readFileSync(tokenPath, 'utf8') === apiToken) fs.unlinkSync(tokenPath)
  } catch {}
})

for (const signal of ['SIGINT', 'SIGTERM']) {
  process.on(signal, () => server.kill(signal))
}

server.on('error', error => {
  console.error(`RecallX could not start its local scanner: ${error.message}`)
  process.exitCode = 1
})
server.on('exit', (code, signal) => {
  process.exitCode = code ?? (signal ? 1 : 0)
})
