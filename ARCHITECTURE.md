# RecallX architecture

RecallX is a desktop application with three local layers:

```text
React renderer (sandboxed) ── narrow preload IPC ── Electron main process
                                                         │ loopback + session token
                                                         ▼
                                                 FastAPI local service
                                                         │
                                      SQLite / FTS5 / local model caches
                                                         │
                                   folders selected by the user (read-only during indexing;
                                   separately confirmed OS Recycle Bin action is available)
```

## Data flow

- The Electron main process owns native folder selection, path resolution, operating-system file actions, the tray, and the random API token.
- The API indexes metadata and extracted text for user-selected folders. SQLite stores the index under the current OS user's application-data directory.
- FTS5 powers keyword search. Optional embeddings and OCR run locally. Ollama is an optional separate local process for grounded file answers.
- Search feedback, saved collections, annotations, and observed activity are stored in the local database. Ask Your Files conversation history is stored in the renderer's local storage until cleared.

## Trust boundaries

- Renderer JavaScript has no Node.js integration. The preload exposes typed, task-specific IPC methods.
- Electron rejects untrusted senders and navigation, restricts popups, and sets a Content Security Policy.
- The API binds to `127.0.0.1`; requests require a random token generated for each app session.
- File paths are resolved and checked against selected folder roots before reading or opening. ZIP members are read in memory under size, count, and compression-ratio limits; the archive is never extracted to disk.

## Extension points

RecallX does not load third-party plugins yet. See [`plugins/README.md`](plugins/README.md) for the proposed manifest, permissions, isolation boundary, and contribution path. Until a reviewed plugin host exists, parsers and search integrations belong in the core repository.
