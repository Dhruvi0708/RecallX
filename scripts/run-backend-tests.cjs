const fs = require('node:fs')
const path = require('node:path')
const { spawnSync } = require('node:child_process')

const backend = path.resolve(__dirname, '..', 'backend')
const projectPython = process.platform === 'win32'
  ? path.join(backend, '.venv', 'Scripts', 'python.exe')
  : path.join(backend, '.venv', 'bin', 'python')
const python = fs.existsSync(projectPython) ? projectPython : (process.platform === 'win32' ? 'python' : 'python3')
const command = process.platform === 'win32'
  ? `"${python}" -m pytest -q tests`
  : `${python} -m pytest -q tests`
const result = spawnSync(command, { cwd: backend, stdio: 'inherit', shell: process.platform === 'win32' })

if (result.error) {
  process.stderr.write(`Could not start backend tests with ${python}: ${result.error.message}\n`)
  process.exit(1)
}
process.exit(result.status ?? 1)
