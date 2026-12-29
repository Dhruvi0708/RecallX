# RecallX

<img src="assets/recallx-icon.png" alt="RecallX logo" width="72" />

**Find the file you remember, even when you forget its name.**

RecallX is an open-source Windows desktop app that indexes folders you choose. Search filenames, document text, and screenshot OCR from one place, preview the result, or bring up Quick Recall over another app. The index lives on your computer and core search works without an account or cloud service.

## Narrated demos

See RecallX **0.1.0 beta candidate** in action with English narration, on-screen captions, and the fictional Northstar Studio library.

<a href="https://cdn.jsdelivr.net/gh/Dhruvi0708/RecallX@main/docs/demo/RecallX-Product-Demo-Narrated.mp4"><img src="docs/demo/RecallX-Demo-Thumbnail.png" alt="Play the narrated RecallX product demo" width="720" /></a>

- [Play the product demo](https://cdn.jsdelivr.net/gh/Dhruvi0708/RecallX@main/docs/demo/RecallX-Product-Demo-Narrated.mp4) · 1:20 · 1080p landscape · [MP4 on GitHub](docs/demo/RecallX-Product-Demo-Narrated.mp4)
- [Play the social demo](https://cdn.jsdelivr.net/gh/Dhruvi0708/RecallX@main/docs/demo/RecallX-Social-Demo-Narrated.mp4) · 0:40 · 1080p portrait · [MP4 on GitHub](docs/demo/RecallX-Social-Demo-Narrated.mp4)

## Download for Windows

**[Request the Windows installer from the maintainer](https://github.com/Dhruvi0708)** · [Build the installer from source](RELEASE_GUIDE.md#local-package-commands)

The **RecallX 0.1.0 Windows 11 x64** installer is a private beta candidate. Ask the maintainer for `RecallX-0.1.0-Windows-x64.exe` (241.1 MiB) and its matching `SHA256SUMS.txt`. Public downloads are pending the [release gates](docs/RELEASE_READINESS.md).

1. In the download folder, run `Get-FileHash .\RecallX-0.1.0-Windows-x64.exe -Algorithm SHA256` in PowerShell and compare the full hash with `SHA256SUMS.txt`.
2. Run the matching installer as your Windows user and start RecallX from the Start menu. The installer is unsigned, so Windows may show an unknown-publisher warning. Verify the source and checksum before running it.
3. In RecallX, add a folder, wait for indexing, and search for a word in one of its files. **Preferences → About RecallX** shows the product version. The bundled API has its own internal version.

The standard installer bundles Electron and Python. Meaning search and CLIP need optional local model downloads. Speech transcription also needs the optional faster-whisper runtime. Ask Your Files uses an installed Ollama model. Legacy Office extraction is experimental and requires Java plus separately approved Tika setup. See the [private beta guide](docs/PRIVATE_BETA_GUIDE.md) for requirements and testing steps.

## Screenshots

Captured from RecallX using the fictional Northstar Studio library.

[Watch the short screen walkthrough](docs/screenshots/walkthrough.gif).

![RecallX dashboard](docs/screenshots/dashboard.webp)

[Advanced Search](docs/screenshots/advanced-search.webp) · [Quick Recall](docs/screenshots/quick-recall.webp) · [File Preview](docs/screenshots/file-preview.webp) · [Memory Search](docs/screenshots/memory-search.webp) · [Knowledge Graph](docs/screenshots/knowledge-graph.webp) · [Saved Projects](docs/screenshots/saved-projects.webp) · [Time Machine](docs/screenshots/time-machine.webp) · [Digital Declutter](docs/screenshots/digital-declutter.webp) · [Ask Your Files](docs/screenshots/ask-your-files.webp) · [Privacy Center](docs/screenshots/privacy-center.webp)

## Features

| Feature | What it does |
|---|---|
| Automatic File Indexing | Scans selected folders and watches for changes. |
| Quick Recall | Opens a global search window with keyboard navigation, recents, and file actions. |
| Advanced Search | Searches by keyword, phrase, Boolean expression, close spelling, and combined filters. |
| Memory Search | Offers keyword fallback and optional semantic or hybrid retrieval when local embeddings are ready. |
| Universal File Preview | Opens supported text, image, document, and media previews with source references where available. |
| Screenshot Intelligence | Searches OCR and color and finds visually similar images. CLIP retrieval for images and video frames remains experimental. |
| Personal Knowledge Graph | Shows connections inferred from indexed files, folders, and topics. |
| Automatic Project Discovery | Suggests clusters and lets you curate and save workspaces. |
| Memory Time Machine | Browses observed file activity by time. |
| Document Version Intelligence | Finds possible versions and duplicates and compares extracted text. |
| Digital Declutter | Reviews storage and duplicate candidates and uses the Windows Recycle Bin after confirmation. |
| Memory Rediscovery | Surfaces earlier work and lets you pin, dismiss, or pause recommendations. |
| Ask Your Files | Uses optional local Ollama to answer with cited passages. A live cited answer passed on the fictional fixture, and broader answer-quality checks remain open. |
| Additional Content Support | Imports bookmarks and email exports. Speech transcription and Tika legacy Office extraction remain experimental. |
| Dashboard and User Experience | Shows local library status, setup, theme controls, and Privacy Center. |

The [feature tracker](docs/FEATURE_COMPLETION_TRACKER.md) distinguishes automated evidence from pending Windows acceptance. The [format matrix](docs/SUPPORTED_FILE_FORMATS.md) lists coverage for PDF, modern Office, text, images, archives, and supported media.

## Architecture

```mermaid
flowchart LR
  subgraph Device["User's device"]
    R["React + TypeScript renderer"] --> P["Sandboxed Electron preload"]
    P -->|"Validated IPC"| E["Electron main process"]
    E -->|"Loopback with session token"| A["FastAPI"]
    E --> N["Windows picker, shortcut, and Recycle Bin"]
    F["Selected folders"] --> W["Filesystem watcher and incremental scanner"]
    A --> W
    W --> X["Document extraction and RapidOCR"]
    X --> S["Local app data: SQLite, FTS5, and vectors"]
    A --> H["Keyword, semantic, and hybrid retrieval"]
    H --> S
    H --> M["Optional local FastEmbed and CLIP models"]
    A --> O["Optional local Whisper runtime and Ollama service"]
  end
```

Electron gives the React UI native Windows actions through a restricted bridge. FastAPI separates local indexing and inference from the renderer. SQLite keeps metadata and extracted text in a single local database, with FTS5 for fast keyword lookup and local vectors for optional semantic retrieval.

After discovery, the scanner detects changed files, extracts supported content or OCR and commits metadata plus searchable text. Search applies scope and filters, ranks FTS5 results, optionally combines meaning and keyword rankings, then presents matched text, source references and available previews. Read the [architecture notes](ARCHITECTURE.md) and [security policy](SECURITY.md).

## Benchmarks

A fixed synthetic fixture contains 30 documents and 28 labeled queries, with 8 held out. Across the seven answerable held-out queries, the bounded keyword fallback improved recall@10 from **0.50 to 0.86**, nDCG@10 from **0.52 to 0.89**, and MRR from **0.57 to 1.00**. In the refreshed run, P@5/P@10 were **0.20/0.10** and uncached held-out latency for this path was **22.3 ms median / 36.6 ms p95**. Precision divides by the requested list size, even for short result lists. None of the three labeled no-result queries returned a match.

A separate synthetic index returned 100 results from 100,000 records in 93.9 ms uncached and 7.0 ms cached on the earlier Windows host run. Its 2.3% recall ceiling came from 4,348 labeled matches and the 100-result response cap. The separate 10,000-file text scan measured 74.9 seconds. These fixtures measure specific workloads. See [benchmark commands and raw results](docs/BENCHMARKS.md).

With tests and packaging active, the candidate's 100,000-record run took 1,066 ms uncached and 34.5 ms cached. Its 1,000-file scan ran at 20.9 files/s. See the [candidate scale run](docs/benchmarks/library-release-candidate.json) for memory and timing details.

An offline run with cached BGE weights indexed all 30 fixtures and returned every labeled match in the top ten for the seven answerable held-out queries. Semantic and hybrid modes both returned results for the one held-out query with no relevant file. See the [local model benchmark](docs/benchmarks/semantic-search-release-candidate.json).

## Develop and test

Node.js 22 and Python 3.13 match the CI configuration. Run these commands in PowerShell from a Windows x64 development machine.

```powershell
git clone https://github.com/Dhruvi0708/RecallX.git
cd RecallX
npm ci
python -m venv backend/.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-build.txt

npm run electron:dev
# For backend-only development on authenticated loopback
node scripts/start-local-api.cjs

npm run test:all
npm run build
npm run package:win
```

Run the desktop launcher and backend-only commands in separate sessions. The desktop launcher starts the backend itself. The current candidate passed **120 backend tests and 11 Electron/renderer tests**, with one Windows symlink test skipped due to missing privilege. CI builds and tests on Windows, Linux and macOS. Desktop packaging and tagged candidate workflows run on native hosts and produce artifacts. See [developer setup](docs/DEVELOPER_SETUP.md), [Windows acceptance](docs/WINDOWS_MANUAL_TEST_GUIDE.md) and [release packaging](RELEASE_GUIDE.md).

| Path | Purpose |
|---|---|
| `src/` | React renderer and Quick Recall |
| `electron/` | Native windows, preload and IPC |
| `backend/` | FastAPI, indexing, SQLite and optional model integrations |
| `scripts/` | Test, benchmark, packaging and smoke runners |
| `website/` | Project landing page |
| `docs/` | Guides, benchmark results and release evidence |

## Privacy, help and contributions

Only selected folders are indexed. Extracted text and optional model weights are stored under the current Windows account. The index uses OS permissions and has no separate encryption. The Privacy Center manages history, backups, the index, and optional local models. Tika runs with the current user's filesystem and network access when enabled. See the [user guide](USER_GUIDE.md), [troubleshooting](docs/TROUBLESHOOTING.md) and [security policy](SECURITY.md).

See [contribution guidelines](CONTRIBUTING.md), the [changelog](CHANGELOG.md) and [third-party notices](THIRD_PARTY_NOTICES.md). RecallX is licensed under [AGPL-3.0-only](LICENSE) and maintained by [Dhruvi0708 and contributors](https://github.com/Dhruvi0708/RecallX/graphs/contributors).
