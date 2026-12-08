const { spawnSync } = require('node:child_process')
const fs = require('node:fs')
const path = require('node:path')

const root = path.resolve(__dirname, '..')
const backend = path.join(root, 'backend')
const includeTranscription = process.argv.includes('--with-transcription')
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

const pyInstaller = spawnSync(python, ['-m', 'PyInstaller', '--version'], { cwd: backend, encoding: 'utf8' })
if (pyInstaller.status !== 0) {
  console.error('Installing the backend packaging tool from backend/requirements-build.txt...')
  const install = spawnSync(python, ['-m', 'pip', 'install', '-r', path.join(backend, 'requirements-build.txt')], { cwd: backend, stdio: 'inherit' })
  if (install.status !== 0) process.exit(install.status || 1)
}

const args = [
  '-m', 'PyInstaller', '--noconfirm', '--clean', '--onedir', '--name', 'recallx-api',
  '--distpath', path.join(backend, 'dist'), '--workpath', path.join(backend, 'build'),
  '--paths', backend,
  '--collect-all', 'fastembed', '--collect-all', 'rapidocr',
  '--collect-all', 'pymupdf', '--collect-all', 'cv2',
]
if (includeTranscription) {
  const runtimeCheck = spawnSync(python, ['-c', 'import faster_whisper, ctranslate2, av'], { cwd: backend, encoding: 'utf8' })
  if (runtimeCheck.status !== 0) {
    console.error('The optional speech runtime is not installed. Install backend/requirements-transcription.txt in backend/.venv, then retry.')
    process.exit(runtimeCheck.status || 1)
  }
  args.push('--collect-all', 'faster_whisper', '--collect-all', 'ctranslate2', '--collect-all', 'av')
}
args.push(path.join(backend, 'recallx_api', 'launcher.py'))
const result = spawnSync(python, args, { cwd: backend, stdio: 'inherit', windowsHide: true })
if (result.error) {
  console.error(`RecallX could not package the local API: ${result.error.message}`)
  process.exit(1)
}
if (result.status !== 0) process.exit(result.status || 1)

const executable = path.join(backend, 'dist', 'recallx-api', process.platform === 'win32' ? 'recallx-api.exe' : 'recallx-api')
if (!fs.existsSync(executable)) {
  console.error('The backend packaging command completed without producing its expected executable.')
  process.exit(1)
}
console.log(`Packaged RecallX backend${includeTranscription ? ' with local transcription support' : ''} at ${path.relative(root, executable)}`)
