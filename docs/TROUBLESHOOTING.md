# Troubleshooting RecallX

## The desktop app opens but indexing/search is unavailable

1. Quit RecallX from its system-tray menu and start it again.
2. Check `%LOCALAPPDATA%\RecallX\logs\main.log` and `api.log` for startup and health-check errors.
3. Confirm the files under `%LOCALAPPDATA%\RecallX` are writable and there is free disk space.
4. Do not start another API on RecallX's port or expose it on your network. The desktop app creates a per-session token; remove manually created token copies and restart if a local service token is reported missing.
5. Redact personal paths before sharing logs. Never share `local-api.token`, database files, extracted text or model cache content.

If the packaged Electron executable exits before opening a window, capture Windows version/architecture, installer checksum, `%LOCALAPPDATA%\RecallX\logs\main.log`, `api.log`, and any crash dump metadata. Do not attach private library contents. This startup case is a release blocker until reproduced on a clean supported Windows system.

## A file is missing from search

- Confirm its extension is listed in [Supported file formats](SUPPORTED_FILE_FORMATS.md) and its folder was selected.
- Check `.recallxignore`, skipped build directories, file access permissions and the scan's unsupported/error counts.
- Run a rescan after changing a file or ignore rule. Network and removable drive watcher behavior may take longer to reconcile.
- Encrypted/corrupt/oversized files may have metadata indexed but no extracted text.

## Meaning search or AI answers are unavailable

- Keyword search works without any model.
- Meaning search needs its optional local embedding model. Turn off Offline mode only if you intend to download from the displayed model source; wait for hash verification before enabling it.
- Ask Your Files needs Ollama installed separately, running locally and an installed selected model. RecallX does not silently install Ollama. Answers are generated and may be incorrect; verify citations.
- Transcription and CLIP require the matching optional package/runtime and model. A disabled control in the standard package is not a successful test.

## Preview or extraction fails

Close the document in other software and try again. Check file size and format limits. Preview/search extraction does not execute Office macros or HTML, but malformed documents still exercise third-party parsers. Avoid enabling optional Tika for untrusted legacy Office files: its Java process is not OS-isolated.

## Cleanup did not move a file

RecallX may refuse if the indexed content hash or path changed, the item is a link/reparse point, the file is locked, it matches a sensitive path, or Windows Recycle Bin access failed. Rescan, refresh the candidate list and review the exact native confirmation. RecallX has no permanent-delete fallback. Check the Recycle Bin before retrying.

## Model download was interrupted or failed verification

Refresh Privacy Center status. Incomplete model files should not be treated as ready. Retry only from the app's explicit download action. If a model remains corrupted, remove its optional cache from Privacy Center and retry with a reliable connection. Keep Offline mode enabled if you do not want network access.

## Where to get help

See [SECURITY.md](../SECURITY.md) for private security reporting and [Windows manual verification](WINDOWS_MANUAL_TEST_GUIDE.md) for reproducible checks. Do not attach personal files or local RecallX databases to public issues.
