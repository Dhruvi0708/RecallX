# RecallX feature completion tracker

Audit baseline: 2026-12-08. Status is evidence-based. “Implemented but unverified” means code exists but the acceptance criteria have not passed their required automated and manual checks. None of features 1–15 is marked **Verified complete** by this audit.

Percentages are **not yet reported**: the project did not have a feature-level acceptance checklist with pass evidence. Counts will be added per feature after each criterion in `FEATURE_COMPLETION_PLAN.md` is numbered and verified. A successful TypeScript/Vite build alone does not count as functional verification.

| # | Feature | Status | Automated tests | Manual verification | Known limitations / blockers |
|---:|---|---|---|---|---|
| 1 | Automatic file indexing | Automated criteria substantially covered; Windows manual validation pending | Scanner and watcher tests cover create/modify/delete/move, ignore edits, inaccessible folders, extraction failures, interrupted scans, duplicate prevention, unchanged-file extraction reuse, scan concurrency, and polling recovery selection for network paths | Windows deep/network/removable drive, permission/lock and packaged restart checks pending | Non-local volume reconciliation runs every 5 minutes; actual mapped-share/removable-drive behavior remains unverified |
| 2 | Quick Recall | Automated helper/shortcut policy covered; Windows window validation pending | 9 Electron/renderer tests cover shortcut validation/conflict/fallback, immediate keyword results, semantic upgrade, keyword fallback and hybrid failure | Native shortcut ownership, keyboard/window lifecycle, preview and Explorer/copy actions pending | Existing Windows global shortcut conflicts are environment-dependent; semantic model stays optional |
| 3 | Advanced Search | Automated correctness/cache coverage; large-library evidence being recorded | Search tests cover phrase/Boolean/typo, combined metadata and folder/file scope, highlighting/source references, invalid ranges and per-database cache isolation; mutation invalidation regressions included | UI filter combinations and feedback persistence pending | Benchmark top-k relevance metric and target-library latency are not a relevance guarantee |
| 4 | Memory Search | Implemented but unverified | Semantic/search tests exist; vague-query and uncertainty evaluation pending | Offline/no-model and representative query checks pending | Coarse image colors; optional model; no robust object/layout understanding |
| 5 | Universal File Preview | Implemented but unverified | Extraction tests exist; broad format/large/corrupt preview suite pending | Visual/source navigation checks on Windows pending | Office rendering fidelity and some source positions limited |
| 6 | Screenshot Intelligence | Implemented but unverified | Extraction/visual tests require broader OCR, persistence and resource cases | Representative OCR/collection workflow pending | No complete local semantic image/object model |
| 7 | Personal Knowledge Graph | Implemented but unverified | Graph relationship/export tests pending | Keyboard, large graph and file-opening checks pending | Most edges derive from shared topics/folders |
| 8 | Automatic Project Discovery | In progress | Project curation, persistence and refresh tests pending | Pin/merge/split/rename/membership/export workflow pending | Auto-membership refresh and per-project activity stream absent; earlier UI changes unverified |
| 9 | Memory Time Machine | Implemented but unverified | Retention/session/rename event tests pending | Opt-out, retention and timeline navigation pending | Only observed metadata events; no historical content reconstruction |
| 10 | Document Version Intelligence | Implemented but unverified | Duplicate/version/group tests need broader fixtures | Compare/timeline review pending | Probable versions can produce false positives; rename linkage limited |
| 11 | Digital Declutter | Implemented but unverified | Path and exact-byte estimate tests need broader cases | Windows Recycle Bin round trip pending | Reclaim estimate covers indexed exact duplicates only |
| 12 | Memory Rediscovery | Implemented but unverified | Recommendation and persistence tests pending | Weekly/On This Day, pause/dismiss/pin review pending | Ranking is local heuristic; sparse-library relevance may be weak |
| 13 | Ask Your Files | Implemented but unverified | Existing API coverage incomplete for grounding, citations, injection and stream failures | Ollama/no-model/low-memory setup pending | Optional Ollama; saved-note editing and saved-project scope incomplete |
| 14 | Additional Content Support | In progress | Extraction suite exists; hostile archive/media/transcript cases pending | Packaged optional-dependency check pending | Legacy Office, speech transcription, managed imports and semantic video frames missing |
| 15 | Dashboard and User Experience | Implemented but unverified | No full renderer interaction suite identified | Themes, accessibility, reduced motion, onboarding and sample isolation pending | OS thumbnails can fall back; comprehensive interaction/visual validation absent |

## Verification ledger

| Check | Result | Evidence / scope |
|---|---|---|
| `npm run build` | Passed on 2026-12-08 | TypeScript project build and Vite production bundle; compilation only |
| `git diff --check` | Passed on 2026-12-08 | Existing working-tree edits; Git reported LF-to-CRLF normalization warnings only |
| `backend/.venv/Scripts/python.exe -m pytest -q` | Passed: 47 tests on 2026-12-08 | Scanner/watcher/search/storage/privacy/semantic/lifecycle tests; no FastAPI lifecycle deprecation warnings. Tests include unchanged-content reuse, mid-read file mutation, inaccessible-folder preservation, network-path retry selection, watcher recovery, hybrid ranking fusion, and transactional rollback. |
| `node --test electron/*.test.cjs src/*.test.mjs` | Passed: 9 tests on 2026-12-08 | Existing file policy plus shortcut registration/conflict/fallback and Quick Recall keyword/hybrid behavior |
| `npm run build` | Passed on 2026-12-08 | TypeScript project build and Vite production bundle; compilation only |
| `node --check electron/main.cjs`; `node --check electron/preload.cjs`; `git diff --check` | Passed on 2026-12-08 | Syntax checks and whitespace validation; Git emitted LF-to-CRLF normalization warnings only |
| `npm run package:win` | Partial / blocked on 2026-12-08 | Windows x64 PyInstaller backend package completed and license inventory generated 561 entries / 256 license texts with 0 review gaps. electron-builder created `release/win-unpacked` but NSIS setup failed fetching its GitHub-hosted build resource (`getaddrinfo ENOTFOUND github.com`); no installer was produced. |
| `node scripts/smoke-packaged.cjs` | Failed in this environment on 2026-12-08 | Packaged Electron executable exited `2147483651` before writing API/UI success markers. This does not establish whether the packaged application itself is defective or launch is restricted by this environment; it must be rerun on a normal Windows desktop. |
| Clean Windows packaged startup | Pending | Re-run `npm run package:win` with GitHub access, then installer and clean startup validation; target device checks are in `docs/WINDOWS_MANUAL_TEST_GUIDE.md` |
| Synthetic search and real disk scan benchmarks | Passed on 2026-12-08 | 1k/10k/50k/100k synthetic search; 1k/10k real filesystem scans and unchanged rescans. Raw results: `docs/benchmarks/milestone1-2026-12-08.json` and `docs/benchmarks/milestone1-rescan-2026-12-08.json`; see `docs/BENCHMARKS.md` for values and top-100 metric caveat |
| Windows manual validation | Pending | Exact steps, expected outcomes, failures, and troubleshooting in `docs/WINDOWS_MANUAL_TEST_GUIDE.md` |

## Worktree changes known at audit start

The worktree already contained edits in `backend/recallx_api/main.py`, `scanner.py`, `storage.py`, `text_extraction.py`, `visual_search.py`, `electron/main.cjs`, `electron/preload.cjs`, `src/App.tsx`, `src/global.d.ts`, `src/styles.css`, and `docs/ROADMAP_3_15_STATUS.md`. These predate the plan/tracker files; inspect their diffs before modifying and preserve them. This pass added `invalidate_search_cache()` after committed file-index mutations, library reset/restore, and relevance feedback, with regressions for stale search results after folder removal and feedback updates.

## Current blockers and release risks

- Windows manual filesystem and installer checks require a functioning native Electron runtime and suitable network/removable-drive fixtures.
- Optional local embedding/Ollama/vision/speech dependencies may require model downloads, substantial RAM/disk, and license review; they must remain optional and local.
- No current run in this audit proves all existing 15 feature categories work end-to-end.
- No release signing credentials or public release validation are established by this tracker.

Update this tracker after each milestone with exact commands, outcomes, fixture scope, machine/runtime for benchmarks, manual steps and unresolved failures. Do not replace pending items with “complete” based on source presence.

## Milestone 1 exit status

**Not complete.** Automated tests and current benchmarks pass, but Windows installer/native-window/network/removable-drive checks remain. HTTP-level ASGI integration tests could not safely run in this restricted Windows environment: initializing the asyncio loop attempts a socket-pair operation that blocks/gets denied. The exact FastAPI lifespan function was exercised directly without removing tests; route behavior is covered through direct handler tests. The backend executable packaged, but the NSIS download failed because GitHub DNS/network access is unavailable; the unpacked Electron executable also exited before its smoke markers. Target Windows/CI must run HTTP integration tests, installer smoke tests, and filesystem checks. Treat indexing, Quick Recall, and Advanced Search as automated-verified with target-environment validation pending, not fully complete.
