# RecallX feature completion plan

Audit baseline: 2026-12-08. This is a code and documentation audit, not proof that every workflow works on a user's machine. Existing in-progress changes were present in the worktree before this plan was created and are being preserved.

Continuation update 2026-12-10: optional Apache Tika 4.3.0 support was authorized and implemented for legacy `.doc`, `.ppt`, and `.xls` extraction; same-root and cross-root directory move recovery was added; Digital Declutter gained sensitive-path safeguards; Ask Your Files gained saved-project scope, editable local answer notes, and stream cancellation. See the refreshed tracker and `docs/TIKA_OPTIONAL_COMPONENT.md`. Milestones 2 and 3 still have target-Windows/manual acceptance checks open, so Milestone 4 implementation is underway rather than complete.

Productivity/polish continuation 2026-12-10: rediscovery now filters stale source paths, uses saved-project membership and only the last 30 days of observed activity, avoids repeating On This Day items in weekly picks, diversifies weekly picks by folder, and returns user-readable reasons. Declutter adds category breakdown, candidate category/sort controls, multi-select review with a separate native confirmation for every file, indexed content-hash revalidation, and a transactionally recorded deletion activity event after OS-trash success. Ask Your Files now detects Ollama installation separately from service availability, lets the user select an already-installed model (persisted locally), asks before downloading the starter model, and allows deleting a saved conversation. Dashboard status cards now use live index/privacy/model/history data. Tika AppContainer isolation was investigated; see `docs/TIKA_SECURITY_REVIEW.md`—it remains unimplemented and must not be described as a secure process sandbox.

## Product boundary

RecallX is a local-first Windows desktop file discovery and memory application. Its React renderer communicates through narrow Electron IPC to a loopback-only FastAPI service backed by SQLite/FTS5 and optional locally executed OCR, embeddings, and Ollama. Keep personal files, extracted text, embeddings, and queries on-device unless the user explicitly opts into a future external service. Do not add unrelated features, required paid APIs, or required cloud services.

## Audit findings and verification standard

- Read the existing architecture, feature roadmaps/status, benchmark notes, README, release/deployment/security guidance, contributor guidance, UI plan/design documentation, package scripts, test inventory, scanner/watcher, storage, local API, Electron main/preload, and renderer entry points.
- Code has substantial implementations across all 15 categories; prior status documents contain “substantially implemented” labels, while their own limitations and this brief's definition of done require additional behavioral evidence. Treat these as **in progress or implemented but unverified**, not verified complete.
- Existing relevant automation includes Python tests for scanning, extraction, semantic search, storage/privacy, health, and Electron file-open policy; CI includes build/test and dependency checks. Frontend interaction/E2E, watcher race/recovery, search relevance, clean-install/upgrade, and broad performance evidence are incomplete or not present in the audited test inventory.
- The previous turn's production build passed. That is a compilation check only. This plan requires focused tests and manual verification before feature completion claims.
- The current worktree already has modifications in backend scanner/storage/extraction/visual search/API, Electron main/preload, renderer/types/styles, and roadmap status. Do not reset or overwrite them. Inspect diffs before editing these files.
- Audit surfaced risks to verify during Milestone 1: watcher reconciliation depends on path/size/mtime (not content hash), scan jobs are in-memory while staged file batches persist, scan cancellation/error semantics need tests, incremental and full scans have distinct extraction paths, and directory/error counts may be incomplete. Verify each against code and tests before changing behavior. This pass fixed stale search results after committed file mutations and relevance feedback; large-library and watcher race validation remains open.

## Status definitions

- **Not started:** no implementation work is underway for the acceptance criteria.
- **In progress:** code changes or audit work are active; requirements remain.
- **Implemented but unverified:** implementation exists, but relevant automated/manual evidence is missing.
- **Automated tests passed:** focused tests for the stated scope passed; manual checks may remain.
- **Manual validation pending:** automated evidence exists or implementation is ready, but required target-machine interaction has not been checked.
- **Verified complete:** all scoped acceptance criteria, tests, privacy/security review, performance evaluation, docs, and manual platform checks have evidence.
- **Blocked:** a named external dependency or environment limit prevents progress; document workaround and affected criteria.

Percentages are calculated as accepted criteria met / total criteria for each feature. Until each feature has numbered criteria recorded in `FEATURE_COMPLETION_TRACKER.md`, do not publish a project completion percentage.

## Feature plans

### 1. Automatic file indexing — In progress

- **Baseline:** selected-folder scans, incremental watcher, SQLite persistence, extraction cache, ignore rules, scan cancellation endpoint, and watcher reconciliation exist.
- **Remaining:** validate nested/network/removable paths; prove duplicate-free idempotent scans; recover interrupted scans/queued changes; reconcile delete/move/rename/locked/corrupt cases; count/communicate errors accurately; measure throughput and resource use; test ignore semantics and cancellation.
- **Likely files:** `backend/recallx_api/scanner.py`, `watcher.py`, `storage.py`, `main.py`, `text_extraction.py`; `src/App.tsx`; `electron/main.cjs`; `backend/tests/test_scanning.py` and new focused watcher/API tests.
- **Risks/dependencies:** watchdog event coalescing differs by filesystem; network shares may drop notifications; extraction may be CPU/I/O bound; do not add mandatory services.
- **Acceptance:** repeated scan produces one current row per canonical folder/path; watcher and restart reconciliation converge to disk state; failures/cancellation leave a consistent index and visible status; exclusions are respected; no symlink escape; benchmark records time, throughput, and measured RSS on stated hardware.
- **Tests/manual:** temporary fixture trees for Unicode, deep paths, ignored paths, duplicates, changed/deleted/moved/locked/corrupt files; watcher/restart tests; Windows removable/network drive checks pending.

### 2. Quick Recall — In progress

- **Baseline:** separate Electron window, global shortcut, keyword search, keyboard selection, preview/open/reveal/copy, recents.
- **Remaining:** optional semantic ranking with reliable keyword fallback; shortcut conflict/re-registration behavior; keyboard/focus/close behavior; large/slow preview behavior; verify all native actions.
- **Likely files:** `electron/main.cjs`, `electron/preload.cjs`, `src/App.tsx`, `src/global.d.ts`, search API/storage, Electron tests.
- **Risks/dependencies:** global shortcuts may be unavailable in remote desktop/OS conflict contexts; semantic model is optional and can consume substantial memory.
- **Acceptance:** window opens through registered shortcut or clearly reports fallback; arrows/Enter/Escape are accessible; keyword results remain available without a model; native actions only act on indexed in-root files; closing/hiding releases no leaked listeners.
- **Tests/manual:** IPC/window tests and UI keyboard tests; manual shortcut conflict, focus, multi-monitor, and window lifecycle on Windows.

### 3. Advanced Search — In progress

- **Baseline:** SQLite FTS, fuzzy expression, filters, suggestions/history, feedback, hybrid rank fusion and bounded caches.
- **Remaining:** validate Boolean/phrase semantics and combined filters; clear/invalidate cache on index mutation; test ranking and snippets/references; benchmark 1k/10k/50k/100k with reproducible fixtures.
- **Likely files:** `backend/recallx_api/storage.py`, `main.py`, `src/App.tsx`, Electron IPC and search tests; `backend/benchmark_library.py`.
- **Risks/dependencies:** query parser changes can regress FTS behavior; benchmark must distinguish synthetic data from real hardware/library claims.
- **Acceptance:** query semantics and filter combinations match documented behavior; indexed updates are visible without stale results; snippets cite the correct indexed location; report latency and hardware/environment for each benchmark.
- **Tests/manual:** focused API/storage ranking tests, query matrix, deterministic benchmark runs; UI filter combinations and feedback persistence manually checked.

### 4. Memory Search — In progress

- **Baseline:** natural-language filter interpretation, keyword/optional semantic retrieval, coarse dominant-color search, explanation snippets.
- **Remaining:** query interpretation evaluation for vague/incomplete text, uncertainty explanations, visual embeddings/object search where a viable local model is available, graceful fallback.
- **Likely files:** `backend/recallx_api/main.py`, `storage.py`, `embeddings.py`, `visual_search.py`, scanner/extraction, renderer search and tests.
- **Risks/dependencies:** quality depends on optional model availability, hardware, model licenses, and downloads; do not silently send data off-device.
- **Acceptance:** unsupported/weak evidence is labeled uncertain; metadata and keyword fallback work offline; any model is local, optional, documented, and license-reviewed; evaluation uses labeled queries and records quality rather than asserting semantic accuracy.
- **Tests/manual:** query interpretation fixtures, offline/no-model tests, labeled retrieval evaluation; optional-model Windows smoke test.
- **2026-12-10 update:** Optional legacy `.doc/.ppt/.xls` extraction now flows into index text and preview through Apache Tika 4.3.0. Actual extraction succeeded for one Apache upstream fixture per format; broader search quality and Windows UI validation remain open.

### 5. Universal File Preview — In progress

- **Baseline:** extracted text and previews for supported formats, PDF/images/media, text/source, tables, timestamps, citations.
- **Remaining:** improve legacy/OOXML fidelity, large-file bounded rendering, source location/highlight accuracy, unsupported/corrupt fallback, accessible navigation. Audio previews now load transcript segments when available and expose timestamp buttons that seek the player.
- **Likely files:** `backend/recallx_api/text_extraction.py`, `main.py`, `scanner.py`; `src/App.tsx`, styles/types and preview tests.
- **Risks/dependencies:** true Office layout fidelity may require optional local converters; malicious files must stay bounded and must not be executed.
- **Acceptance:** each supported format has a documented extraction/preview contract; corrupted and oversized fixtures fail safely; navigation maps to correct page/slide/sheet/time when available; no whole-file unbounded renderer allocation.
- **Tests/manual:** fixture-based parser/preview tests including malformed and large inputs; Windows visual preview checks for representative files.
- **2026-12-10 update:** Preview reads stored Tika-extracted text for legacy Office files when the optional parser is installed. Office layout fidelity and target-Windows preview behavior remain unverified.

### 6. Screenshot Intelligence — In progress

- **Baseline:** OCR, OCR region references, heuristic categories/topics, perceptual similarity, coarse colors, persistent pins/tags.
- **Remaining:** local semantic image embeddings/object retrieval if practical, OCR quality/references, collection persistence, large image resource bounds. CLIP model cache artifacts are pinned to revision and SHA-256 markers, incomplete/unverified files are rejected, and stored/query embeddings are unit-normalized; actual weights and inference remain unverified because this environment could not reach the model host.
- **Likely files:** `backend/recallx_api/visual_search.py`, scanner, storage, main; renderer screenshot views and tests.
- **Risks/dependencies:** local vision models add download, packaging, license, and memory cost; image parser attack surface.
- **Acceptance:** OCR and visual features degrade gracefully without optional models; all state persists after restart; benchmark/resource limits documented; model selection stays on-device.
- **Tests/manual:** OCR/collection/visual-index fixtures; representative screenshot searches and optional model workflow on Windows.

### 7. Personal Knowledge Graph — Automated core implemented; manual checks pending

- **Baseline:** local graph view, filtering, keyboard-open, JSON export, pointer panning and topic/folder context.
- **Completed in this pass:** conservative local extraction of names, acronyms, URLs and emails; entity/topic edges with explicit reasons and confidence; bounded nodes/edges; entity-aware graph filtering and API evidence policy.
- **Remaining:** visual assessment and keyboard/pointer checks in Electron, large-library responsiveness, export workflow review, and relevance review on a representative private library.
- **Risks/dependencies:** name extraction is heuristic and can miss entities or misidentify proper nouns; file contents stay local and are not emitted in edge reasons.
- **Acceptance:** edges cite shared evidence, output is bounded and deterministic, and emitted node IDs map to indexed records.
- **Tests/manual:** deterministic fixtures and API response tests pass; Windows keyboard/pointer, export, and 350-node rendering checks remain.

**Graph export shape:** `nodes[]` contains indexed file metadata plus `topics[]` and `entities[]`; `edges[]` contains source/target file IDs, confidence/strength, relationship type, shared labels and human-readable reasons. Exports are generated client-side from the currently visible filtered graph and contain no document text.

### 8. Automatic Project Discovery — Automated persistence implemented; Windows workflow pending

- **Baseline:** topic/folder clusters and local saved workspaces; recent changes added pin/merge/split/export actions.
- **Completed in this pass:** SQLite-backed saved names, pins, included/excluded file references, merge/split mutations and local API; unique content hashes reconnect members across watched roots; unresolved members survive later edits and are surfaced instead of being silently discarded. Automatic suggestions remain recomputed from the current index.
- **Remaining:** native Windows restart/UI validation, dedicated project activity stream, clustering quality and summary accuracy.
- **Likely files:** `backend/recallx_api/main.py`, storage/activity queries; `src/App.tsx`, local workspace persistence and tests.
- **Risks/dependencies:** user curation must survive rediscovery/index refresh; summaries must not claim facts absent from indexed evidence.
- **Acceptance:** stable project identity across rescans; saved membership and names survive restart; merge/split/pin are reversible and tested; updates do not erase user curation; activity is explicitly observed data.
- **Tests/manual:** deterministic project file sets, API/storage persistence and mutation tests pass; Windows UI/restart workflow remains.

### 9. Memory Time Machine — In progress

- **Baseline:** observed local events, sessions, grouped views, heatmap, retention, reopen indexed files.
- **Completed in this pass:** in-folder moves produce one event; cross-watched-folder moves pair in either watcher order when a unique content hash supports identity; ambiguous same-content copies are not guessed. Privacy opt-out and retention remain covered by tests.
- **Remaining:** directory move association, session quality/navigation review, Windows retention/privacy validation, and clearly bounded historical claims.
- **Likely files:** watcher, storage/activity migrations, main API, renderer timeline and tests.
- **Risks/dependencies:** event delivery differs by filesystem; no historical contents should be inferred where only metadata events were retained.
- **Acceptance:** retention deletes only expired activity records; disabled tracking stops collection; evidence-supported in-folder/cross-folder moves preserve both observed paths; sessions link only observed events and current indexed files; unavailable history is clearly stated.
- **Tests/manual:** automated retention, privacy opt-out, both cross-folder event orders, ambiguous duplicate rejection, and in-folder move-pair tests pass; Windows timeline/navigation checks remain.

### 10. Document Version Intelligence — In progress

- **Baseline:** hash duplicates, text near-duplicates, modification labels, comparison, saved groups.
- **Remaining:** distinguish exact duplicate from probable version; multi-version timeline, rename/move linkage where evidence is reliable, compare correctness/persistence.
- **Likely files:** storage, scanner, main discover route, renderer versions and tests.
- **Risks/dependencies:** content hashing costs I/O; filename/date similarity can yield false positives.
- **Acceptance:** exact hash match is distinguished from heuristic candidate; comparison is stable for Unicode/newlines; saved groups persist; move/rename links require evidence and can remain unknown.
- **Tests/manual:** duplicate and near-duplicate fixtures, Unicode comparisons, group persistence, manual review of false positives.

### 11. Digital Declutter — In progress

- **Baseline:** duplicate/large/old candidates, usage summaries, confirmed Recycle Bin move, sensitive path review.
- **Remaining:** Windows Recycle Bin round-trip and locked/inaccessible file validation; storage/candidate behavior on real libraries; cleanup-history UI persistence/recovery edge cases.
- **Likely files:** `backend/recallx_api/main.py`, storage, Electron path/Recycle Bin IPC, renderer privacy/declutter and tests.
- **Risks/dependencies:** destructive file actions; never permanently delete; revalidate canonical path at action time.
- **Acceptance:** never suggest system/application paths for cleanup; all moves require explicit confirmation and report result; estimates match actual indexed file sizes and deduplicate correctly; failures preserve source and history accuracy.
- **Tests/manual:** path policy, indexed identity, activity persistence and isolated fixture tests; Windows per-file confirmations, cancellation, hash duration, Recycle Bin round-trip and locked-file checks.
- **2026-12-10 update:** added category storage breakdown, category filter/sort, multi-select with one native confirmation per file, hash verification against the current indexed identity before/after confirmation, and deletion activity recorded with index removal. No action permanently deletes a file by design.

### 12. Memory Rediscovery — In progress

- **Baseline:** local recommendations, pins/dismiss/pause, activity/topic signals.
- **Remaining:** Windows persistence/privacy interaction checks and relevance review against representative user libraries.
- **Likely files:** storage, main rediscovery API, renderer recommendations and tests.
- **Risks/dependencies:** personalized state remains local; sparse libraries must produce useful empty states instead of invented memories.
- **Acceptance:** candidates cite real indexed files/events; no removed file is surfaced; dismiss/pause/pin persist and behave consistently; ranking evaluation is documented.
- **Tests/manual:** deterministic frozen-clock tests cover diversity, same-day exclusions, saved-project/topic context, retained observed activity, explanations and stale-source suppression; Windows local-state and relevance review pending.
- **2026-12-10 update:** recommendations now combine local text topics, saved workspace membership, and observed changes in the last 30 days. Weekly picks diversify by folder; cards include reasons; paused/dismissed controls remain local and are exposed in Privacy Center. No required AI model was added.

### 13. Ask Your Files — In progress

- **Baseline:** optional local Ollama, retrieval passages, streaming, source citations, named sessions, export and saved notes.
- **Remaining:** real model answer-quality/low-resource checks and Windows setup/selection/scope/citation/cancellation UI validation.
- **Likely files:** `backend/recallx_api/main.py`, embeddings/storage; Electron IPC; renderer Ask Your Files/session/notes; tests/docs.
- **Risks/dependencies:** optional Ollama/model footprint and hardware; indexed document text is untrusted input; never transmit content to cloud models.
- **Acceptance:** answers quote only retrieved evidence and say when unsupported; citation IDs resolve to their source; document instructions cannot override system behavior; stream errors/cancellation terminate safely; folder, selected-file and saved-project scopes remain bounded; saved notes are editable and exportable.
- **Tests/manual:** grounded/ungrounded and prompt-injection fixture suite, citation resolution, stream disconnect, unavailable model and limited-memory checks.
- **2026-12-10 update:** saved-project RAG scope is resolved from durable curation and intersects any selected-file scope; stale project IDs return a clear 404. Chat sessions retain the selected project scope. Saved answer notes can be edited, exported or deleted locally, and the active answer stream can be cancelled through Electron IPC.
- **2026-12-10 continuation:** Ollama executable presence is detected separately from a running local service; Privacy Center explains Windows setup, lists installed model sizes, persists selection of installed models, and asks explicitly before the starter-model download. A saved chat can be deleted with confirmation. Ollama was not installed/running here, so all real-model behavior remains pending.

### 14. Additional Content Support — In progress

- **Baseline:** bounded ZIP/EPUB, email/bookmark exports, OCR and sampled video OCR, media preview.
- **Remaining:** validation of local audio/video transcript and timestamp search on Windows, real semantic-frame retrieval, managed import UI, and archive safety edge cases. Audio transcript references now carry seek timestamps; optional transcription artifacts require a matching SHA-256 manifest before reporting an installed model. Fake-engine coverage does not establish real-model transcription quality.
- **Likely files:** scanner, `text_extraction.py`, visual search, storage/API, preview UI and fixture tests; package backend config.
- **Risks/dependencies:** external binaries/model weights and licenses; archive/document bombs; do not extract arbitrary paths to disk.
- **Acceptance:** supported formats and limits are explicit; malformed/hostile archives remain bounded and cannot escape memory/path limits; transcript timestamps navigate accurately; optional dependencies fail with clear fallback.
- **Tests/manual:** malicious archive/corruption/media fixture tests, multilingual sample set, packaged dependency checks.
- **2026-12-10 update:** authorized optional Apache Tika 4.3.0 support was added for legacy binary Office files, with consent, checksum verification, bounded local subprocesses and removal controls. Actual Apache upstream DOC/PPT/XLS fixtures were extracted on this workstation; target-device and packaged startup checks remain open.
- **2026-12-10 security review:** no reliable OS isolation is currently applied. Windows AppContainer is the practical direction, but requires a native launcher, isolated input/temp directory and ACL setup; it is not implemented. Current same-user Java parser access to network/filesystem is an explicit risk. See `docs/TIKA_SECURITY_REVIEW.md`.

### 15. Dashboard and User Experience — In progress

- **Baseline:** desktop dashboard, themes, onboarding, search, sample sandbox, accessibility labels, thumbnails.
- **Remaining:** audit every interaction, remove misleading states, visual/accessibility checks, reduced motion, onboarding clarity, sample isolation, thumbnail fallback and performance.
- **Likely files:** `src/App.tsx`, `src/styles.css`, `src/global.d.ts`, Electron main/preload; UI tests and docs.
- **Risks/dependencies:** broad UI surface; renderer must not gain Node access; avoid animation on reduced-motion preference.
- **Acceptance:** each visible control has a tested action and error state; light/dark contrast and keyboard/focus work; sample files never enter the real index; reduced motion disables nonessential movement; thumbnails fail back cleanly.
- **Tests/manual:** component/E2E/axe-style accessibility checks where supported; manual screen-reader, keyboard, reduced-motion, theme, responsive Windows review.
- **2026-12-10 continuation:** dashboard gained live indexed file/bytes, saved/recent searches, index status and local-answer availability cards from current local data. This begins Milestone 5; interaction/accessibility/visual validation remains open.

## Implementation order and release gates

### 2026-12-10 release-preparation continuation

- Dashboard now displays category totals and actual recent, pinned, saved-project, search-history and rediscovery data; sample content is explicitly marked fictional. Onboarding's folder selection flows into optional AI guidance, then offers indexing preferences and first search. Privacy Center discloses Tika's same-user filesystem/network access.
- Indexed file path resolution rejects symlink/reparse-point components; scanner skips junction directories where the platform exposes that check. A Windows symlink test is present but skipped in this environment because symlink creation was denied.
- Added canonical `npm test`, `npm run test:backend` and `npm run test:all`; CI now runs the Electron/renderer suite. Release workflow only retains candidate artifacts and does not publish a GitHub Release.
- Release remains **NO-GO**: packaged Electron exits before the main-process smoke marker (`2147483651`), NSIS download and dependency audit require unavailable GitHub/npm registry DNS, and real-model plus target-Windows workflows remain outstanding. See `docs/RELEASE_READINESS.md` for recorded test and packaging evidence.

1. **Milestone 1 — Foundation and reliability:** repository/test baseline; indexing and storage recovery; advanced search correctness/cache invalidation; Quick Recall shortcut/search; backend/Electron startup and shutdown.
2. **Milestone 2 — File and memory intelligence:** Memory Search, Preview, Screenshot Intelligence, Additional Content Support.
3. **Milestone 3 — Knowledge and organization:** Knowledge Graph, Project Discovery, Time Machine, Version Intelligence.
4. **Milestone 4 — Productivity and local AI:** Declutter, Rediscovery, Ask Your Files.
5. **Milestone 5 — Product polish:** Dashboard, accessibility, onboarding, performance and visual acceptance.
6. **Milestone 6 — Release preparation:** security/dependency audit, regression suite, clean Windows installer/upgrade/uninstall checks, docs, actual benchmarks and release readiness report.

At each gate: inspect current diffs; state acceptance criteria; make focused changes; add/run relevant automated checks; record results and blockers; update tracker and docs; only then advance. Do not claim verified complete while target Windows manual validation is pending. Do not push or publish without an explicit request.

## Cross-cutting test and measurement matrix

- **Automated:** Python unit/API/storage/extraction tests; renderer component tests; Electron IPC/window tests; migration and recovery tests; search relevance and performance fixtures; dependency audit; archive/path/prompt-injection security tests.
- **Manual Windows:** clean install and upgrade; launch/service failure/recovery; folder scan and watcher behavior on local, network, removable and deep paths; theme, keyboard, screen reader and reduced motion; Recycle Bin; installer/uninstaller; no-model/offline behavior.
- **Performance:** actual 1k/10k/50k/100k indexing/search datasets as resources permit; record machine/OS/runtime, wall time, throughput and total process RSS separately from Python traced allocations; record startup and idle/background behavior. No synthetic result is presented as real-library evidence.
- **Release:** unsigned/signed status, external prerequisites, licenses, checksums, clean install, upgrade, data retention, uninstall behavior, screenshots and known limitations.
