# RecallX roadmap status: features 1–15

Status after the December 10, 2026 implementation and release-preparation pass. “Partial” means the user-facing foundation exists, while one or more roadmap capabilities are still missing. See [release readiness](RELEASE_READINESS.md) for verified checks and blockers.

## 1. Automatic file indexing — substantially implemented

**Working:** user-selected folder scans, hash-verified unchanged-file extraction reuse on rescans, local indexing, automatic create/modify/delete/move watching, supported text/OCR extraction, `.recallxignore` resync, bounded scan batches, progress/errors, interrupted-scan recovery, and local persistence. Unreadable subfolders and files retain their last committed indexed data instead of being mistaken for deletions.

**Remaining:** Windows live indexing and failure recovery still need manual validation across large, network, and removable drives; unsupported legacy formats and oversized files are skipped or only partially extracted. See `docs/WINDOWS_MANUAL_TEST_GUIDE.md`.

## 2. Quick Recall — substantially implemented

**Working:** configurable global shortcut with conflict-safe replacement and startup fallback, separate quick-search window, keyboard navigation, recent searches/files, preview, open/reveal, copy path/text, immediate local keyword search, and optional semantic/hybrid result upgrade when semantic indexing is ready.

**Remaining:** native shortcut ownership, window focus/lifecycle, and file actions require manual Windows verification; richer conversational retrieval and thumbnails depend on main-app indexed capabilities.

## 3. Advanced search engine — substantially implemented

**Working:** typo-tolerant search, suggestions and history, highlighted snippets, page/paragraph references, date/type/size/extension filters, Boolean and phrase search, selected-file search, hybrid ranking, match explanations, relevance feedback, bounded SQLite/FTS search, and a bounded backend result cache (3-second TTL, 128 entries) invalidated after committed index and feedback changes. The duplicate renderer cache was removed so it cannot mask those invalidations.

**Working:** the backend search-result cache is now cleared after committed full-scan, watcher upsert/delete, indexed-file/folder deletion, library reset, and database restore operations.

**Remaining:** the included synthetic and disk-scan benchmarks are local measurements, not representative of personal libraries; continue validating less-common metadata mutation/UI paths and on-device search relevance.

## 4. Memory Search — partial

**Working:** natural-language date, folder, category, size, extension, and remembered broad image-color filters; hybrid keyword/meaning retrieval; conversational approximate-memory phrasing; interpreted filter chips; evidence snippets and match explanations; and nearby-term suggestions after empty searches. Image colors are classified locally during indexing.

**Remaining:** robust interpretation of highly vague or incomplete memories, layout/object recognition, and visual/metadata fusion in one ranking pipeline. Color buckets are coarse dominant-color estimates rather than semantic image understanding; existing libraries must be rescanned to populate the new color metadata.

## 5. Universal file preview — substantially implemented

**Working:** PDF page preview, labeled PowerPoint slide and Excel sheet extraction, CSV/XLSX table preview, syntax-colored source text, Markdown rendering, image zoom and OCR overlays, audio/video playback, match highlighting with automatic scroll-to-match and page/slide/sheet navigation, copy text, and Quick Recall preview actions.

**Remaining:** faithful rendered DOCX/PPTX/XLSX layouts, complete language-aware syntax highlighting, and exact source-position navigation in formats without page/slide/sheet extraction (including DOCX).

## 6. Screenshot Intelligence — substantially implemented

**Working:** local OCR, screenshot category heuristics, topic extraction, URL/code/table-like extraction, screenshot text search, perceptual image similarity, local dominant-color indexing, OCR-region preview, and editable on-device screenshot collections using saved pins and tags.

**Remaining:** a bundled local caption model, visual semantic embeddings, and object/meaning search. Current visual similarity is structural perceptual hashing and broad color classification, not image understanding.

## 7. Personal Knowledge Graph — substantially implemented

**Working:** local topic extraction, related-file edges, a graph view, file-type color coding, edge-strength display, connection explanations, folder/topic/date filters, zoom, pointer pan, node opening, and JSON export.

**Remaining:** entity-level relationship extraction and stronger automatic clustering. Edges currently use shared text topics and folder context.

## 8. Automatic Project Discovery — substantially implemented

**Working:** local folder-based and cross-folder topic clusters with summaries, recent-file ordering, and activity dates; saved workspace names, pins, included/excluded membership, merge/split controls, and Markdown summary export persist in the local SQLite database. Saved member references reconnect after a move/re-index when a unique content hash matches; unresolved references are shown instead of silently discarded. New automatically discovered files join by default unless explicitly excluded.

**Remaining:** richer model-based semantic clustering and a dedicated per-project activity stream. Generated clusters are recomputed from the current index; cross-folder clusters use local topic overlap. Windows restart and curation interaction validation is pending.

## 9. Memory Time Machine — substantially implemented

**Working:** observed local file changes with created/modified/deleted counts, session grouping, daily/weekly/monthly activity views, a six-month heatmap, retention and opt-out controls, session search, concise activity summaries, and reopening indexed files from a selected activity period. Cross-watched-folder moves are paired when a unique content hash proves identity, in either watcher event order; ambiguous identical copies are not inferred as moves.

**Remaining:** reconstructing a full project state as it existed on a selected date, and Windows verification of cross-root and directory moves. A 2026-12-10 implementation pass adds queued same-root/cross-root directory move recovery, retaining IDs and project membership for unchanged files; inaccessible/changed-content cases and target-Windows event ordering still need validation. Reopening a period is limited to up to 40 still-indexed files; historical data only exists from when tracking was enabled.

## 10. Document Version Intelligence — substantially implemented

**Working:** content-hash exact duplicates (including differently named copies), near-duplicate text candidates, modified-date timelines, latest-modified labeling, side-by-side text comparison, diff highlights, near-duplicate screenshot lookup, and saved manual version groups.

**Remaining:** rename history linking a file before and after it was moved/renamed when its content changes, and a richer multi-version timeline view. Similar screenshot matching compares perceptual layout, not image meaning.

## 11. Digital Declutter — substantially implemented

**Working:** exact duplicate groups, strongly similar text recommendations, large and old-download candidates, storage by folder/type, estimated reclaimable space from exact copies, confirmed Recycle Bin moves, and local cleanup history with a shortcut to restore items in the Windows Recycle Bin.

**Working:** sensitive-looking indexed paths are now called out for review and excluded from cleanup actions.

**Remaining:** Recycle Bin restoration is completed in Windows Explorer and then acknowledged in RecallX; cleanup history is local to this app profile. Sensitive-looking paths are excluded from cleanup suggestions, and each exact-copy action is individually confirmed and revalidated before moving to the Recycle Bin. Reclaimable bytes count indexed exact duplicates only. Native Windows Recycle Bin/restore behavior remains to be manually verified.

## 12. Memory Rediscovery — substantially implemented

**Working:** forgotten documents, old-to-recent topic connections, On This Day cards, pinning, persistent local dismissals, pause/resume, and weekly file picks ranked partly by activity and topics from pinned memories.

**Remaining:** recommendation ranking remains based on local text overlap rather than a learned model. Dismissed items stay hidden locally; save feedback influences weekly picks through pinned tags and notes.

## 13. Ask Your Files — substantially implemented

**Working:** streamed local Ollama answers, multiple named local chat sessions (up to 50 sessions and 100 turns each), explicit all/folder/selected-file and saved-project answer scope, source passages and clickable preview citations, local model diagnostics/management, document comparison, Markdown export, editable/exportable/deletable local answer notes with checklist extraction, and answer cancellation.

**Remaining:** a guided installation/model-selection wizard for Ollama. Saved-project scope and note editing are implemented but need end-to-end UI validation; no real model answer-quality run has been recorded. Local hybrid retrieval is available when its model is indexed.

## 14. Additional content support — partial

**Working:** bounded ZIP/EPUB extraction, JSON/XML/source indexing, PDF/image OCR, audio/video playback, local OCR of sampled video frames with timestamp search, exported browser bookmark HTML extraction, and local `.eml` / `.mbox` email text extraction (attachments are skipped).

**Working:** optional Apache Tika 4.3.0 extraction for legacy binary DOC/PPT/XLS is available after explicit consent and Java 17+ detection. Official archive SHA-512 is verified; only launcher, libraries, LICENSE and NOTICE are installed under app data; local parser execution has bounds and removal controls. Actual upstream DOC/PPT/XLS fixtures extracted successfully on this workstation. See `docs/TIKA_OPTIONAL_COMPONENT.md` and `docs/benchmarks/legacy-office-tika-2026-12-10.json`.

**Remaining:** packaged target-Windows Tika install/extract/remove and hostile/corrupt/locked-file validation; OS-enforced network isolation is not implemented. Local speech transcription, visual similarity across video frames, multilingual model evaluation, and managed browser-bookmark/email import flows remain incomplete. Current browser and email support indexes exported files from a folder the user chooses.

## 15. Dashboard and user experience — substantially implemented

**Working:** redesigned dashboard, recent/pinned library views, tags and notes, list/grid results, filters, command palette, onboarding, empty/error/progress states, keyboard and screen-reader labels, responsive layouts, dark/light themes, native folder drag-and-drop, customizable accent colors, an interactive fictional sample library, and OS-generated thumbnails in grid search.

**Remaining:** generated thumbnails depend on installed Windows file preview handlers and may fall back to type icons. The sample library is an interactive sandbox with fictional sample records; it does not add files to or search the user’s real index.

**2026-12-10 polish update:** dashboard summary cards now derive index size/count and category totals from local data; recent files, pins, saved projects, search history, rediscovery picks, indexing state and local Ollama status are connected. Onboarding now links folder choice to optional AI guidance and explicit indexing-preference / first-search actions. Screen-reader, keyboard-only, focus restoration, reduced-motion and target-window-size checks remain pending.

## Changes completed in this pass (2026-12-10 continuation)

- Added optional, checksum-pinned Apache Tika 4.3.0 legacy Office extraction with explicit UI consent, Java detection, bounded local execution, install/remove lifecycle controls and real fixture smoke evidence.
- Added same-root/cross-root directory move recovery that retains unchanged file IDs and saved-project memberships; target Windows and inaccessible/changed-content cases remain pending.
- Excluded sensitive-looking files from declutter candidates and added per-file confirmation/revalidation before Recycle Bin moves.
- Added saved-project scoping, editable local answer notes and cancellation for streamed Ask Your Files answers.
- Expanded the Windows manual guide with concrete Tika, directory move, cleanup and answer-scope checks.

## Productivity and product-polish continuation

- Rediscovery uses currently indexed files, local saved-project memberships and only retained observed activity from the last 30 days; it suppresses stale source paths, avoids repeating On This Day memories in weekly picks, diversifies weekly picks by folder and explains each card's evidence. Privacy Center now exposes the local pause control.
- Declutter now shows storage by category, filters/sorts candidate files, supports multi-selection while still requiring one native confirmation per file, verifies SHA-256 against the indexed identity before and after confirmation, and records the deletion activity event in the same transaction as index removal after Recycle Bin success.
- Ask Your Files now distinguishes Ollama installation from service availability, supports selecting already-installed models, persists that choice locally, requires a native consent step before downloading its starter model, and supports deleting named sessions.
- Dashboard status cards display current indexed bytes/files, saved/recent searches, indexing status and optional local-answer status from actual local state.
- Added deterministic rediscovery, cleanup-identity/activity, parser timeout/cancellation/temp-cleanup and Ollama status/selection tests. Real Ollama is unavailable in this environment.
- Investigated Windows AppContainer as a per-process network/filesystem boundary for Tika. It is not implemented; current Tika retains same-user network/filesystem access. See `docs/TIKA_SECURITY_REVIEW.md` for risk and design.

## Earlier changes completed

- Added native folder drag-and-drop; it starts the regular local scan flow.
- Added search across observed sessions and an action to reopen an indexed file from a prior session.
- Added local persistent save/dismiss controls and pause/resume for rediscovery recommendations.
- Kept the earlier local streaming Ask Your Files implementation in the current desktop build.
- Added saved/tagged screenshot collections, date filtering and pointer panning for the knowledge graph, cross-folder topic clusters, and editable saved workspaces with pin/merge/split and Markdown export.
- Added daily/weekly/monthly activity grouping, event summaries, and a confirmed reopen action for indexed session files.
- Added near-duplicate screenshot candidates and on-device saved version groups to version discovery.
- Added exact-copy reclaimable-space estimates, redundant-document suggestions, cleanup history, and a Windows Recycle Bin restore handoff.
- Added weekly rediscovery picks influenced by saved topics and larger persistent local Ask Your Files context, scoped answers, clickable source previews, and saved answer notes.
- Added bookmark-export HTML and `.eml` / `.mbox` content extraction, customizable accent colors, and an interactive sample-library sandbox.
- Added OCR sampling for video frames with timestamped search references, related-memory/project suggestions after empty searches, named local Ask Your Files sessions, sensitive-path review, and generated thumbnails in grid search.

## Overall status

Features 1–15 are **not fully complete**. Core indexing, local search, preview, and discovery work; remaining larger items include image-meaning models, speech transcription, richer project history, target-Windows validation, Tika security/packaging validation, and managed external-data importers. Milestone 2/3 closure remains pending; Milestone 4 is underway through features 11–13.
