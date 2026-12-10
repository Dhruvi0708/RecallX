# RecallX user guide

RecallX indexes folders you choose so you can find files by name, words inside supported files, and (when explicitly enabled) local meaning search. Originals stay in their existing folders. The index and optional model caches are stored in your OS user profile; see [Privacy and local data](README.md#privacy-and-data).

## First run

1. Read the eight-step introduction or choose **Skip setup**. Completion is saved in this app profile.
2. Choose a folder you want indexed. RecallX starts the initial scan and displays progress.
3. Use **Try your first search** to open Search and enter a phrase from a file you know is in the selected folder.
4. Open **Indexing preferences** to choose Balanced or Quiet processing in Privacy Center. Keyword search works without AI. Meaning search, CLIP and Ask Your Files are optional; model downloads are never required during onboarding.
5. Use the displayed Quick Recall shortcut to open a small search window. Change the shortcut in Preferences if another application already uses it.

You can skip onboarding and add folders later. In My Folders, scan another folder or pause watching. `.recallxignore` in a selected folder can exclude paths with one glob pattern per line.

## Search and open files

- Search names, folder paths and extracted text. Use quotes for exact phrases and `AND`, `OR`, `NOT` for supported Boolean queries. Use the filters to narrow by folder, category, date, size, extension or image color when available.
- Choose **Keywords** for exact word search. **Meaning** and **Hybrid** require the optional local semantic model, which is downloaded only after you request indexing. If it is unavailable, keyword search remains available.
- Select a result to preview supported text and media. Use the file actions to open, reveal in Explorer, or copy the path/text. These actions target an indexed file ID, and the app checks its current location.
- Quick Recall accepts keyboard navigation: type a query, use Up/Down to choose, Enter to open, and Escape to close or dismiss.

## Dashboard and Discover

Dashboard counts and recent files come from the local index and local settings. “Recently modified” is based on file metadata, not a record of every time you opened a file. The sample library contains fictional examples and does not alter the real index. Discover offers locally computed projects, graph relationships, observed activity, versions, declutter suggestions and rediscovery recommendations. Recommendations are suggestions; review source names and paths before acting.

## Optional local AI and models

- Semantic search, screenshot embeddings and transcription model downloads use explicit controls in Privacy Center. Confirm the disk estimate before downloading. Offline mode blocks downloads.
- Ask Your Files requires you to install Ollama separately, start its local service and choose an installed model. Its answers can be wrong; open the citations to check each claim against the source.
- Optional Apache Tika parses legacy `.doc`, `.ppt` and `.xls` files and requires Java 17+. It is **not isolated from your Windows user account**. Enable it only for trusted documents; read [Tika's security review](docs/TIKA_SECURITY_REVIEW.md).

## Privacy and recovery

Privacy Center shows indexed metadata and local storage use. You can remove an index entry without deleting its original, use the separately confirmed Recycle Bin action, clear activity/search history, back up or restore the local database, and remove optional model files. Ask Your Files sessions are stored in local browser storage for the app profile and can be deleted from the conversation controls.

For installer, model, indexing or startup errors, see [Troubleshooting](docs/TROUBLESHOOTING.md). Supported extraction behavior is listed in the [file format matrix](docs/SUPPORTED_FILE_FORMATS.md).
