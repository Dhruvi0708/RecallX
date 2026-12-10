# Developer setup

## Requirements

- Node.js 22 and npm.
- Python 3.13 for the current CI environment. Use the project backend requirements and a virtual environment.
- Native system libraries required by OCR/PDF dependencies on Linux; CI installs `libgl1`, `libglib2.0-0` and `libxcb1`.
- A matching native OS/architecture for desktop packaging. Release builds are not cross-compiled.

## Install dependencies

From the repository root:

```powershell
npm ci
python -m venv backend/.venv
backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
```

On macOS/Linux, use `python3`/`python` and `backend/.venv/bin/python -m pip` as appropriate.

## Run RecallX

`npm run electron:dev` starts Vite, the token-protected loopback API and Electron. `npm run dev` is only a browser UI preview; privileged folder selection and native file actions require Electron. The API should only be started by the desktop launcher with a fresh `RECALLX_API_TOKEN`; never bind Uvicorn to a public interface.

## Build and test

```powershell
npm run build
npm test
backend\.venv\Scripts\python.exe -m pytest -q backend\tests
```

`npm test` runs all Electron and renderer Node tests. `npm run test:backend` uses `backend/.venv` when present and runs pytest from the correct backend working directory; otherwise it uses Python from `PATH`. Install `backend/requirements.txt` in that environment first. `npm run test:all` runs both suites. CI also runs Python/npm dependency scans; review their output before preparing a release candidate.

For Windows x64 release-candidate packaging, use `npm run package:win`; the optional transcription runtime has its own `npm run package:win:transcription` command. ARM64 packaging requires a native Windows ARM64 host. Packaging alone does not establish clean-install, upgrade, startup or uninstall correctness; use [the manual Windows guide](WINDOWS_MANUAL_TEST_GUIDE.md).

## Code and data boundaries

Electron renderer changes must use the typed preload surface; do not enable Node integration or expose generic IPC. The local API binds to loopback and authenticates with the per-run token created by Electron. Keep index/model data in app data and never commit `.env.local`, user databases, model files, crash dumps or release artifacts. Run `git diff --check` and review `docs/RELEASE_READINESS.md` before considering a release candidate.
