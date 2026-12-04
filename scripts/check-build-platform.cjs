const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const targets = { win32: 'win32', 'win-arm64': 'win32', linux: 'linux', mac: 'darwin' }
const target = process.argv[2]
if (!targets[target]) {
  console.error('Choose a supported package target: win32, linux, or mac.')
  process.exit(2)
}
if (process.platform !== targets[target]) {
  const label = { win32: 'Windows', linux: 'Linux', mac: 'macOS' }[target]
  console.error(`Build the ${label} release on a native ${label} machine so its bundled Python service matches the target system.`)
  process.exit(1)
}
const requiredArch = target === 'win-arm64' ? 'arm64' : (target === 'win32' || target === 'linux') ? 'x64' : process.arch
if ((target === 'win32' || target === 'win-arm64' || target === 'linux') && process.arch !== requiredArch) {
  console.error(`The ${target === 'linux' ? 'Linux' : 'Windows'} package targets ${requiredArch}; this machine is ${process.arch}.`)
  process.exit(1)
}

const python = process.env.RECALLX_PYTHON || path.resolve(
  'backend', '.venv', process.platform === 'win32' ? 'Scripts' : 'bin',
  process.platform === 'win32' ? 'python.exe' : 'python',
)
if (fs.existsSync(python)) {
  const result = spawnSync(python, ['-c', 'import platform; print(platform.machine())'], { encoding: 'utf8' })
  const machine = result.stdout.trim().toLowerCase()
  const pythonArch = ['amd64', 'x86_64', 'x64'].includes(machine) ? 'x64' : ['arm64', 'aarch64'].includes(machine) ? 'arm64' : machine
  if (result.status === 0 && pythonArch !== process.arch) {
    console.error(`Node.js is ${process.arch}, but the Python environment is ${pythonArch}. Recreate backend/.venv with matching native runtimes.`)
    process.exit(1)
  }
}
