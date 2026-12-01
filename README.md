# RecallX

RecallX is a local-first desktop app that helps people make sense of the files they already have. Phase 2 adds folder discovery and a metadata-only scan, with a guided first-run screen and persistent light/dark themes.

## What works now

- Choose a folder from the native Electron folder picker.
- Recursively discover supported files and show names, relative paths, formats, sizes, and last modified dates.
- See scan progress, stop an active scan, and review file counts by type.
- Search the scanned file list by file name or relative path.
- Switch between light and dark appearance. The choice is remembered on this device.

The scanner does **not** open file contents. It does not yet extract document text, save an index to disk, or provide full-text/semantic search. Scan results live in memory and must be rebuilt after restarting the app or API. Those pieces follow in later phases.

Supported formats include PDF, DOC/DOCX, TXT, RTF, PPT/PPTX, XLS/XLSX, CSV, PNG/JPG/JPEG/WEBP, common source code and markup files, and ZIP metadata. Unsupported files are counted and skipped. Common build folders such as `.git`, `node_modules`, `.venv`, `dist`, and `build` are skipped.

## Stack

- React, TypeScript, Vite, and Tailwind CSS 3.4
- Electron with context isolation, sandboxing, and Node integration disabled
- FastAPI local API, bound to `127.0.0.1`

## Set up and run

Install Node.js and Python, then install frontend dependencies:

```bash
npm install
```

Create the local Python environment and install backend dependencies:

```powershell
cd backend
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Start the API in the `backend` directory:

```powershell
uvicorn recallx_api.main:app --host 127.0.0.1 --port 8765
```

In a second terminal, from the project root, launch the desktop app:

```bash
npm run electron:dev
```

`npm run dev` starts the browser preview. The native folder picker is available in the Electron app.

## Local API

- `GET /api/health` reports whether the local service is running.
- `POST /api/scans` starts a metadata scan for the selected folder path.
- `GET /api/scans/{scan_id}` returns scan progress and the first 100 file details.
- `DELETE /api/scans/{scan_id}` requests cancellation.

Run the API on loopback only. The desktop main process keeps the selected absolute folder path and passes it to the local service; the page receives only a temporary folder ID. Do not expose this API to other devices.

## Verify

```bash
npm run build
cd backend
.venv\Scripts\python.exe -m pytest -q
```
