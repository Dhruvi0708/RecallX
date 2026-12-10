# RecallX release readiness

Audit date: 2026-12-10. This is a repository and local-environment review, not a claim that RecallX is production ready. A local Windows x64 unpacked candidate was produced, but the NSIS installer was blocked by GitHub DNS and no public release was published. Criteria without the required target-Windows or real-model evidence remain open.

## Decision

**NO-GO for public Windows release.** The product has substantial implementation and automated coverage, but the packaged application has not passed a clean Windows first-launch/restart test; manual UI and accessibility checks are open; the local-model capabilities have no real inference acceptance run; and optional Apache Tika runs with the user's normal Windows access. Release candidates can be built for review after the package/startup blocker is resolved, but should not be described as fully verified or secure against hostile documents.

## Feature status

Status names follow the completion tracker. “Implemented — manual verification pending” means code and automated evidence exist for the stated portion; it does not mean the entire feature has passed acceptance.

| # | Feature | Status | Evidence and remaining acceptance |
|---:|---|---|---|
| 1 | Automatic File Indexing | Implemented — manual verification pending | Backend scanner/watcher suite covers core create/change/delete/move, ignore, partial access, restart and retry behavior. Verify network/removable volumes, permissions, locked files, packaged restart and resource use on Windows. |
| 2 | Quick Recall | Implemented — manual verification pending | Shortcut policy and keyword-first/semantic fallback tests pass. Verify real global shortcut conflicts, keyboard focus, window lifecycle, multi-monitor behavior, preview and Explorer actions. |
| 3 | Advanced Search | Implemented — manual verification pending | Query/filter/ranking/cache tests pass. Synthetic search benchmark completed at 1k/10k/50k/100k. UI combinations, persisted relevance feedback, and real-library relevance remain open; benchmark's recall@100 falls to 2.3% at 100k for its constructed query. |
| 4 | Memory Search | Partially implemented | Keyword and optional semantic paths, type interpretation and filters exist. Vague-query quality, uncertainty reporting and representative labeled query evaluation remain open; real local-model quality is not verified. |
| 5 | Universal File Preview | Partially implemented | Supported text, PDF, image/media and Office extraction paths exist with parser bounds and source references. Format-by-format fidelity, malformed/encrypted media, large-file behavior, accessibility and Windows visual review remain open. |
| 6 | Screenshot Intelligence | Implemented — real-model verification pending | OCR, perceptual similarity, color and optional pinned CLIP artifacts are implemented. CLIP weights were not exercised; evaluate labeled queries, cancellation, resource use and persistence on Windows. |
| 7 | Personal Knowledge Graph | Implemented — manual verification pending | Evidence-based graph generation, bounded results, cache and export shape have automated coverage. Check keyboard/pointer use, large graph responsiveness and export on Windows. |
| 8 | Automatic Project Discovery | Implemented — manual verification pending | Saved curation, persistence and membership recovery have backend tests. Check curation/restart workflows and clustering quality on a real library. |
| 9 | Memory Time Machine | Implemented — manual verification pending | Observed move pairing, retention and privacy behavior have tests. Verify watcher ordering, navigation, network/removable roots and history expectations on Windows. |
| 10 | Document Version Intelligence | Implemented — manual verification pending | Exact/near duplicate and group APIs are implemented. Verify grouping persistence, comparison correctness, keyboard access and false-positive review on Windows. |
| 11 | Digital Declutter | Implemented — manual verification pending | Sensitive-path filtering and indexed identity checks exist; cleanup only uses OS Recycle Bin and per-file confirmation. Verify Recycle Bin/restore, locked files, race behavior, cancel and partial failures on Windows. |
| 12 | Memory Rediscovery | Implemented — manual verification pending | Deterministic tests cover stale references, explanations, diversity, saved-project evidence and local pause/dismiss. Relevance and persistence need review with a real library. |
| 13 | Ask Your Files | Implemented — real-model verification pending | Scope/citation/prompt-injection, consent, installed model selection and session deletion are covered in backend tests. Ollama was unavailable, so no actual answer-quality, restart, cancellation or citation-navigation run was performed. |
| 14 | Additional Content Support | Partially implemented | Bounded extraction and one upstream `.doc`, `.ppt`, `.xls` smoke fixture each passed under Tika 4.3.0. Tika is opt-in, its same-user filesystem/network risk is now disclosed in Privacy Center, but it is not OS-isolated; hostile real fixtures and Java/runtime dependency review remain. Do not describe it as sandboxed. |
| 15 | Dashboard and User Experience | Implemented — manual verification pending | Dashboard uses local report/category totals, recent indexed files, pins, saved projects, search history, rediscovery results, live index status and local Ollama status; sample content is labeled fictional. Onboarding is eight steps, skippable/persisted, explains optional AI and links to folder setup, indexing preferences and first search. Screen-reader, full keyboard/focus, contrast, reduced-motion, resizing and interaction review remain. |

No arbitrary completion percentage is assigned. No feature is marked “Verified complete” because its full acceptance criteria include target-environment checks that have not been evidenced here.

## Verification performed in this environment

- `npm run test:backend`: **116 passed, 1 skipped**. The skipped symlink-retarget fixture could not create a Windows symlink because the environment denied the required privilege (WinError 1314); the reparse/symlink refusal path remains manually unverified on Windows.
- `npm test`: **11 passed**. `package.json` now provides canonical `test`, `test:backend` and `test:all` commands; the Windows backend runner uses a shell wrapper because direct Node-child execution triggers a native `_sqlite3` DLL initialization failure in this environment.
- `npm run build`: passed after Dashboard, onboarding, privacy disclosure, and storage category changes.
- `python -m compileall -q backend/recallx_api`, `node --check electron/main.cjs`, `node --check electron/preload.cjs` and `git diff --check`: passed.
- Existing Windows synthetic benchmark (`docs/benchmarks/milestone1-2026-12-08.json`): staging/indexing 1,000 plain text fixtures took 4.0 s (250 files/s); 10,000 took 74.9 s (134 files/s), with 78.6 MB peak working set at 10k. This does not include OCR, image extraction, semantic indexing, removable/network drives, or user documents.
- Existing SQLite query benchmark: 100k synthetic files returned 100 results in 93.9 ms uncached and 7.0 ms cached, but recall@100 was 2.3% for its known relevant set. These numbers are workload-specific; relevance needs work/evaluation before any quality claim.
- Existing one-run Tika smoke check on Windows 10.0.26200 / Java 23.0.1 / Tika 4.3.0: `.doc` 2.13 s, `.ppt` 1.72 s, `.xls` 1.72 s. One small upstream fixture per format is not a stress or security test.
- Live Ollama, CLIP inference and transcription model evaluation: **not run**. Model tests in the backend suite use mocks unless explicitly stated otherwise.
- `npm run package:win`: renderer build, PyInstaller backend package, license inventory (561 dependency entries / 256 distinct license texts / 0 manual license metadata gaps), and Electron `win-unpacked` packaging succeeded. NSIS failed fetching a GitHub-hosted tool because `getaddrinfo ENOTFOUND github.com`; no installer was produced.
- `node scripts/smoke-packaged.cjs`: failed with exit code `2147483651` before writing the main-process smoke log. Electron exited before loading `electron/main.cjs`; the exact native cause is unresolved and remains a release blocker.
- `npm audit --omit=dev --audit-level=high`: blocked by `getaddrinfo ENOTFOUND registry.npmjs.org`; no advisory result obtained. `pip-audit` could not run because the module is not installed, and package-index network access is unavailable; no Python advisory result obtained.

## Security findings

### Electron

The main and Quick Recall windows set `contextIsolation: true`, `nodeIntegration: false`, and `sandbox: true`. Navigation and popups are restricted; the preload exposes task-specific calls rather than raw IPC. Main-process IPC handlers check the sender URL, and privileged file operations route through indexed IDs. Permission requests/checks are denied. Packaged CSP should allow only the local API; development Vite sources are enabled only in dev mode. `style-src 'unsafe-inline'` remains because the renderer uses inline styles. Review all IPC changes with the Electron tests before release.

### Local API

The launcher binds Uvicorn to `127.0.0.1` and creates a random 256-bit per-run bearer token. CORS allows the two development origins and no credentials. The token file is in the current user's app-data directory; Windows file mode bits do not provide a boundary against other processes running as the same user, and local malware in that account may recover it. Treat the token as protection against ordinary browser-origin requests and accidental exposure, not a defense against same-user malware. Never bind the service to `0.0.0.0` or expose it to a LAN.

File APIs resolve indexed relative paths under the selected root. A new hardening change rejects symlinks/reparse points in indexed paths; validate that it works on supported Windows, including junctions and races. SQLite uses parameterized queries in the reviewed search/storage paths. Do not return local paths or snippets from diagnostics.

### Document extraction

The built-in parsers use input, output, archive member/count/ratio, image-pixel and text-size bounds. ZIP/EPUB members are read in memory and not extracted to disk. OOXML external relationships are not followed. Parsing is not equivalent to executing a document, but every parser and native dependency remains an attack surface. Validate corrupt/encrypted/oversized/hostile fixtures and process resource bounds on the target Windows packages.

### Apache Tika

Optional Tika is downloaded only after explicit consent and archive SHA-512 verification, runs without starting a service, and has process/time/output limits. It currently inherits the backend user's filesystem and network access. Windows AppContainer isolation is **not implemented**. Keep Tika explicitly optional, clearly warn users, accept only trusted files, and treat AppContainer isolation or disabling it for public builds as a release gate. Do not change firewall rules to simulate process isolation.

### Optional models and Ask Your Files

CLIP and transcription model snapshots use pinned revisions and SHA-256 checks; local caches can be removed. Ollama is a separate user-installed local process and its endpoint is loopback. No personal content is sent to a hosted AI service by the current answer flow. Still verify model origins and real artifact hashes, interrupted downloads, removal, offline behavior, scope/citation integrity, prompt injection and safe answer rendering with actual models before release.

## Packaging and manual release gates

The packaging scripts exist for standard Windows x64, Windows x64 with the optional transcription runtime, and Windows ARM64. The NSIS packaging process also creates an unpacked app directory. Their existence is not successful verification. Run the exact commands in `WINDOWS_MANUAL_TEST_GUIDE.md`; install and test from a clean standard-user Windows profile, with no Node.js or Python installed. Test first launch, restart, upgrade with existing data, uninstall retention, and clean uninstall. Record Windows build, architecture, app logs and smoke markers. No signing/notarization is configured unless the corresponding secrets exist.

Release automation now retains candidate builds as workflow artifacts only. It does not create a public GitHub Release. Manual review and an explicit release action remain necessary.

## Blocking issues

1. Reproduce and resolve packaged Electron/backend startup failure and pass standard, transcription-enabled and unpacked Windows smoke/install checks. The latest local unpacked candidate reproduced the pre-main exit code `2147483651`.
2. Complete Windows manual feature workflows in `WINDOWS_MANUAL_TEST_GUIDE.md`, including filesystem watchers, Quick Recall, Recycle Bin and upgrade/uninstall persistence.
3. Complete screen-reader, keyboard-only, focus restoration, reduced-motion, contrast and resizing checks; add UI automation/accessibility checks where practical.
4. Run real CLIP, faster-whisper and Ollama workflows with labeled fixtures; record quality, resources, cancellation and restart behavior. A mock is not evidence of inference quality.
5. Decide the public-release policy for unsandboxed optional Tika, and finish the dependency/SBOM and installed-Java advisory review.
6. Run `npm audit --omit=dev --audit-level=high` and `python -m pip_audit -r backend/requirements.txt` against the exact release commit once package-index access is available; resolve or explicitly review findings.

## Non-blocking but required documentation work

- Maintain the supported-format matrix and state clearly which capabilities are optional or experimental.
- Keep benchmark scope/hardware/runtime notes with each new measurement; do not extrapolate synthetic results to user libraries.
- Record installer signing status and checksum verification steps. Do not claim auto-update, encryption at rest, Tika sandboxing or cloud AI.

## Exact developer verification commands

From repository root, with Node dependencies installed:

```powershell
npm run build
npm test
node --check electron/main.cjs
node --check electron/preload.cjs
git diff --check
```

For the backend, use the project virtual environment:

```powershell
backend\.venv\Scripts\python.exe -m pytest -q backend\tests
backend\.venv\Scripts\python.exe -m pip_audit -r backend\requirements.txt
npm audit --omit=dev --audit-level=high
```

Packaging commands must run on the matching native Windows architecture:

```powershell
npm run package:win
npm run package:win:transcription
npm run package:win-arm64
```

Run package commands one at a time and review `release/` artifacts, smoke logs, checksums and installer behavior. A successful compile or packaging command alone does not change the NO-GO decision.
