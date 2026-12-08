# RecallX roadmap status: features 3–15

Status after the December 8, 2026 implementation pass. “Partial” means the user-facing foundation exists, while one or more roadmap capabilities are still missing.

## 3. Advanced search engine — substantially implemented

**Working:** typo-tolerant search, suggestions and history, highlighted snippets, page/paragraph references, date/type/size/extension filters, Boolean and phrase search, selected-file search, hybrid ranking, match explanations, relevance feedback, and bounded SQLite/FTS search.

**Remaining:** a dedicated search-result cache and broader performance profiling. Search cache behavior is not claimed.

## 4. Memory Search — partial

**Working:** natural-language date, folder, category, size, and extension filters; hybrid keyword/meaning retrieval; interpreted filter chips; evidence snippets and match explanations; query suggestions when available.

**Remaining:** robust vague/incomplete query interpretation, visual color/layout clues, visual/metadata fusion in one ranking pipeline, and stronger alternative-query guidance.

## 5. Universal file preview — substantially implemented

**Working:** PDF page preview, Office/spreadsheet extracted text, CSV/table data, code and Markdown text, image zoom and OCR overlays, audio/video playback, matching page/paragraph references, copy text, and Quick Recall preview actions.

**Remaining:** syntax-highlighted source preview, rendered DOCX/PPTX/XLSX fidelity, and exact source-position navigation across every format.

## 6. Screenshot Intelligence — partial

**Working:** local OCR, screenshot category heuristics, topic extraction, URL/code/table-like extraction, screenshot text search, perceptual image similarity, and OCR-region preview.

**Remaining:** a bundled local caption model, visual semantic embeddings, object/meaning search, dominant-color search, and editable screenshot collections. Current visual similarity is structural perceptual hashing, not image understanding.

## 7. Personal Knowledge Graph — partial

**Working:** local topic extraction, related-file edges, a graph view, file-type color coding, edge-strength display, connection explanations, folder/topic filters, zoom, node opening, and JSON export.

**Remaining:** pointer pan, date filters, semantic entity relationships, and stronger automatic clustering.

## 8. Automatic Project Discovery — partial

**Working:** local folder-based project suggestions with topic summaries, recent files, and activity dates.

**Remaining:** semantic clustering across folders, saved virtual workspaces, editable membership, merge/split, pinning, project-specific activity, new-file membership updates, and summary export.

## 9. Memory Time Machine — partial

**Working:** observed local file changes, session grouping, a six-month activity heatmap, retention and opt-out controls, session search, and opening an indexed file from a prior session.

**Remaining:** daily/weekly/monthly session views, project reconstruction for a selected date, optional work summaries, and reopening an entire session. Historical events are only available from when tracking was enabled.

## 10. Document Version Intelligence — partial

**Working:** content-hash exact duplicates, near-duplicate text candidates, latest-modified labeling, side-by-side text comparison, diff highlights, and image-similarity lookup.

**Remaining:** saved/manual version groups, dedicated version timelines, renamed-copy detection, and a near-duplicate screenshot dashboard.

## 11. Digital Declutter — substantially implemented

**Working:** duplicate groups, large and old-download candidates, storage by folder/type, safe recommendations, and confirmed Recycle Bin moves through the Windows desktop app.

**Remaining:** recoverable-space estimates, redundant-document recommendations, cleanup history/restore workflow, and broader protected-folder audits.

## 12. Memory Rediscovery — substantially implemented

**Working:** forgotten documents, old-to-recent topic connections, On This Day cards, pinning, persistent local dismissals, and a pause/resume control.

**Remaining:** recommendation ranking personalized from dismiss/save feedback, active-project resource suggestions, weekly cards, and in-search recommendations.

## 13. Ask Your Files — partial

**Working:** streamed local Ollama answers, multi-turn context within the active panel, source passages/citations, local model diagnostics/management, document comparison, and Markdown export.

**Remaining:** persistent chat history, explicit project/folder question scope and selected-file scope, structured notes/action extraction, exact clickable source locations, optional local reranking, and a complete setup wizard. Conversations are not saved across app restarts.

## 14. Additional content support — partial

**Working:** bounded ZIP/EPUB text extraction, JSON/XML/source text indexing, PDF/image OCR, and audio/video playback.

**Remaining:** legacy binary DOC/PPT/XLS extraction, local Whisper transcription and timestamp search, video-frame visual search, multilingual model evaluation, browser imports, and local email archive import.

## 15. Dashboard and user experience — substantially implemented

**Working:** redesigned dashboard, recent/pinned library views, tags and notes, list/grid results, filters, command palette, onboarding, empty/error/progress states, keyboard and screen-reader labels, responsive layouts, dark/light themes, and the new native folder drag-and-drop flow.

**Remaining:** customizable accent colors, a guided sample library, and generated thumbnails for broader file types.

## Changes completed in this pass

- Added native folder drag-and-drop; it starts the regular local scan flow.
- Added search across observed sessions and an action to reopen an indexed file from a prior session.
- Added local persistent save/dismiss controls and pause/resume for rediscovery recommendations.
- Kept the earlier local streaming Ask Your Files implementation in the current desktop build.

## Overall status

Features 3–15 are **not fully complete**. Core search, preview, indexing-backed discovery, and several UX flows work; the remaining items above require additional implementation. In particular, vision understanding, transcription, persistent project/chat models, and external-data importers are not delivered by this release.
