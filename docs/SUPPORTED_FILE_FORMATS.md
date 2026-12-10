# Supported file format matrix

This matrix describes the current extension allowlist and extraction code. A file being indexed does not guarantee full visual/layout fidelity. Per-file limits, parser failures, encryption and unsupported codec details may cause content extraction to be empty while metadata remains indexed.

| Kind | Extensions | Indexed content | Preview / limits |
|---|---|---|---|
| Text, notes and source | `.txt`, `.md`, `.rtf`, `.csv`, `.json`, `.xml`, `.html`, `.css`, `.py`, `.js`, `.ts`, `.jsx`, `.tsx`, `.java`, `.c`, `.cpp`, `.log`, `.yaml`, `.yml`, `.toml`, `.ini`, `.sql`, `.sh`, `.bat`, `.ps1`, `.ipynb` | Local text extraction | Text preview; general input cap is 40 MiB and extracted content is bounded. HTML is treated as text and not executed. |
| PDF | `.pdf` | Embedded text; local OCR for image-only pages | Page text and OCR references; page count, rendered pixels, text and output are bounded. |
| Modern Office | `.docx`, `.pptx`, `.xlsx` | OOXML text, table values and ordered slide text | Extracted-text preview, not Office layout rendering. Archive/XML member, count and size limits apply; DTD/entity declarations are rejected. |
| Legacy Office | `.doc`, `.ppt`, `.xls` | Apache Tika 4.3.0 only when explicitly installed | Requires system Java 17+. Same-user filesystem/network permissions; not OS sandboxed. Trusted files only. |
| Images | `.png`, `.jpg`, `.jpeg`, `.webp` | Local OCR plus visual hash/color; optional CLIP embeddings | Image preview and OCR regions. Maximum image dimension product is bounded at 40 million pixels. CLIP requires an explicitly downloaded model; actual retrieval quality remains unverified. |
| Archives / e-books | `.zip`, `.epub` | Selected text-like members read in memory | No extraction to disk. Member count, per-member/total bytes and compression ratio are bounded. |
| Email | `.eml`, `.mbox` | Local headers/body and only safe, small text attachments | Message/attachment counts and bytes are bounded. Import remains local; URLs are not visited. |
| Audio | `.mp3`, `.wav`, `.m4a`, `.ogg`, `.flac` | Optional faster-whisper local transcription | Playback preview. Transcription requires a transcription-enabled package and explicit model download. |
| Video | `.mp4`, `.webm`, `.mov`, `.mkv`, `.avi` | Sparse local OCR sampling; optional local transcription and CLIP frame search | Video preview, transcript timestamps and optional frame references. A 2 GiB source cap applies to extraction; codec support depends on bundled OpenCV/Electron runtime. |
| Browser bookmarks | HTML bookmark export selected through managed import | Titles, folder labels and URLs as inert text | Import is opt-in; RecallX does not inspect browser profiles or navigate to URLs. |

Other file types may appear as unsupported counts in scan summaries but are not extracted into full text. Build folders including `.git`, `node_modules`, `.venv`, `dist` and `build` are skipped by default. Files and folders matching `.recallxignore` are excluded from indexing.

The standard Windows package does not include faster-whisper. The separate transcription-enabled package is experimental until its Windows model/runtime workflow has been verified. See [release readiness](RELEASE_READINESS.md) for open platform and model tests.
