# RecallX

RecallX is a local-first desktop app that helps people find information across their files. It combines a versioned SQLite library, FTS5 keyword search, local text extraction, on-device OCR, and optional semantic retrieval.

## What works now

- Choose folders from the native Electron folder picker. Completed indexes persist across restarts.
- Recursively discover supported files and store names, relative paths, formats, sizes, and modified dates in a private local database.
- Extract searchable text locally from plain text, source files, CSV, RTF, PDF, DOCX, PPTX, and XLSX files.
- OCR screenshots, PNG/JPG/WEBP images, and image-only PDF pages on the local CPU; search recognized text and preview the source image with OCR region overlays and confidence details.
- Search indexed file names, folder paths, and extracted document text from the Search page.
- Search by meaning with local BGE-small embeddings over passages, with vectors and model cache stored on this device.
- Combine full-text and meaning retrieval with hybrid search, ranked locally using weighted reciprocal rank fusion; each match shows which retrieval method found it.
- Refine search results by folder and file category, then sort by best match, most recently modified, or name.
- Review file names, types, sizes, modified dates, and matching text snippets.
- See scan progress, stop an active scan, and review file counts by type.
- Switch between light and dark appearance. The choice is remembered on this device.

RecallX reads supported document text and performs local OCR on screenshots, supported images, and image-only PDF pages. It does not modify or upload original files. Semantic indexing downloads model weights once from Hugging Face when the user enables it; document contents and embeddings remain local. AI answers are a later milestone. Legacy binary Office formats (`.doc`, `.ppt`, `.xls`) and archives are listed as metadata but do not yet have text extraction.

After installing this update, scan your folders again to add OCR text and screenshot preview data to existing library entries.

Supported types include PDF, DOC/DOCX, TXT, RTF, PPT/PPTX, XLS/XLSX, CSV, PNG/JPG/JPEG/WEBP, common source code and markup files, and ZIP metadata. Unsupported files are counted and skipped. Common build folders such as `.git`, `node_modules`, `.venv`, `dist`, and `build` are skipped.

## Stack

- React, TypeScript, Vite, and Tailwind CSS 3.4
- Electron with context isolation, sandboxing, and Node integration disabled
- FastAPI local API, bound to `127.0.0.1`
- SQLite with a versioned schema and FTS5 index in the current user's application data folder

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
cd ..
```

From the project root, launch the desktop app and local scanner together:

```powershell
npm run electron:dev
```

For the built desktop preview, run `npm run electron:preview`. `npm run dev` starts the visual browser preview; native folder selection and local indexing require Electron.

The SQLite database is stored at `%LOCALAPPDATA%\RecallX\recallx.sqlite3` on Windows. It is local application data and is not part of the repository.
The index contains extracted document text, OCR line coordinates/confidence, and semantic vectors; it is not separately encrypted yet and access follows the current Windows account's file permissions. OCR uses RapidOCR with ONNX Runtime; semantic embeddings use FastEmbed on the local CPU. OCR boxes and confidence values are saved locally for screenshot preview overlays. The optional semantic model is cached in the RecallX application-data folder; after the first model download, semantic and hybrid search work offline.

## Local API

- `GET /api/health` reports whether the local service is running.
- `POST /api/scans` starts a local metadata and text scan for the selected folder.
- `GET /api/scans/{scan_id}` returns scan progress and the first 100 file details.
- `DELETE /api/scans/{scan_id}` requests cancellation.
- `GET /api/folders` returns saved folders and the latest completed scan summaries.
- `GET /api/search?q=...` searches file names, folder paths, and extracted text using FTS5. Optional `folder_id`, `category`, and `sort` parameters narrow or reorder results.
- `POST /api/semantic/index` starts local passage embedding for the current library; poll `GET /api/semantic/index/{job_id}` and `GET /api/semantic/status` for progress.
- `GET /api/semantic/search?q=...` retrieves passages by local vector similarity. Optional `folder_id`, `category`, and `sort` parameters narrow or reorder results.
- `GET /api/hybrid/search?q=...` fuses local keyword and meaning rankings. It requires a ready semantic index and accepts the same filters.
- `GET /api/files/{file_id}/preview` streams an indexed image preview from its original folder after verifying it remains inside the selected library.

Run the API on loopback only. The desktop main process keeps the selected absolute folder path and passes it to the local service; the renderer receives only a temporary folder ID. Do not expose this API to other devices.

## Verify

```bash
npm run build
cd backend
.venv\Scripts\python.exe -m pytest -q
```
