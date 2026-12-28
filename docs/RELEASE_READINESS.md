# RecallX release readiness

This report records the Windows 0.1.0 private beta candidate and the preceding alpha evidence. Criteria without target-device, accessibility, model, or security evidence remain open.

## Windows 0.1.0 candidate decisions

| Audience | Decision | Evidence |
|---|---|---|
| Resume and portfolio | GO | The local architecture, test suite and reproducible search evaluation are ready to discuss. Describe the installer as a private beta candidate. |
| Private beta | GO for controlled testing | Use the local unsigned Windows 11 x64 candidate and disposable files. Use the acceptance guide to report outcomes. |
| Public stable release | NO-GO | Clean Windows acceptance, older-version upgrade evidence and dependency risk disposition are outstanding. |

| Classification | Current issue |
|---|---|
| Release blocker | Run the core workflows on a second Windows 11 x64 device using a standard account, including Recycle Bin and restore, native shortcut and accessibility. |
| Release blocker | Verify an actual prior-version upgrade and index migration with a prior installer or an authentic historical user-data fixture. Same-version repair is covered separately. |
| Release blocker | Resolve or explicitly accept the Python Pillow advisory and remaining Electron packaging advisories before public distribution. |
| Non-blocking limitation | The candidate is unsigned. Disclose the publisher warning and publish the matching SHA-256 with any authorized artifact. |
| Experimental feature restriction | Semantic/hybrid retrieval passed in a small offline BGE fixture. CLIP and faster-whisper still need real-model checks, and local answers still need wider acceptance. The base installer omits the faster-whisper runtime. |
| Experimental feature restriction | Keep Tika off for the initial stable distribution until isolation and supported-Java extraction are verified. Continue indexing legacy Office filenames and metadata. |
| Deferred improvement | Validate performance on representative real libraries and on additional operating systems and architectures. |

The [Windows acceptance guide](WINDOWS_MANUAL_TEST_GUIDE.md) and [private beta guide](PRIVATE_BETA_GUIDE.md) contain the tester steps and failure reporting template. Use one clean Windows 11 x64 account with disposable files and complete the checklist. Supply a previous-version installer or historical test database if one exists. Optional AI and Tika tests require approved local components or explicit download consent.

### Candidate audit refresh

- The final Windows 11 x64 artifact is `release/candidate/RecallX-0.1.0-Windows-x64.exe`, 252,825,837 bytes. SHA-256 is `a78bbdda592aa05664b78b6af740f93930a77ccfa17e008ae9cc1e95141416ea`. The unsigned installer, checksum manifest, release metadata and bundled About screen use version `0.1.0`. The API reports `0.3.0` internally. The license inventory covers 561 dependency entries and 255 distinct license texts with zero metadata review gaps.
- `npm run package:win` passed on the development host. The final renderer was then rebuilt and packaged against the just-verified Python bundle in `release/candidate/` so the final discovery change received its own smoke and lifecycle checks. That exact installer passed temporary per-user install, bundled API and renderer launch, same-version repair and relaunch, and uninstall with a separate user-data marker preserved. Smoke launch through renderer checks and exit took 2.20 s unpacked and 5.00 s at installed first launch. A second unpacked smoke passed with Node and Python absent from the app's PATH.

- The packaged renderer smoke now exercises onboarding, About version display, Preferences focus restoration and Versions navigation. The existing automated baseline is 120 passing backend tests, 11 passing Electron/renderer tests and one Windows symlink privilege skip.
- The refreshed [labeled search run](benchmarks/alpha-search-release-candidate.json) reproduced the same ranking metrics for both keyword methods. The production fallback reached held-out recall@10 0.8571 and nDCG@10 0.8895, with median and p95 of 22.3 ms and 36.6 ms for this synthetic set.
- Actual offline embedding and retrieval passed with the existing BGE model. The [run](benchmarks/semantic-search-release-candidate.json) measured 3.923 s to index 30 passages and 261.4 MiB peak process RSS. Semantic and hybrid reached recall@10 1.0000 and nDCG@10 .9885 on the seven answerable held-out queries and both returned results for the one labeled no-result query.
- The installed `qwen2.5:1.5b-instruct` model streamed a correct Friday checkpoint answer with the matching fictional launch plan as its citation. It also returned two appropriate citations for a short saved-project query. The longer comparison returned insufficient evidence, and the empty-project scope returned no sources. The [actual stream results](benchmarks/ollama-release-candidate.json) record 1.477 s to first answer text and 1.932 s total for the warm folder-scoped query. Ollama reported 1.27 GiB allocated for the loaded model. The real UI also passed cancellation without saving, conversation persistence across renderer reload, and confirmed deletion across reload. Broader citation navigation, comparison quality and injection resistance still need acceptance.
- Captured the 11 README screens from the actual Electron renderer using disposable files. The walkthrough checked authenticated indexing, watcher updates, keyword search, file preview and discovery navigation. An unauthenticated folder-list request returned HTTP 401. The accessibility spot check passed light/dark, a 900×700 viewport, reduced-motion detection, the Preferences accessibility tree name, Tab containment, Escape and focus restoration. Source Electron mounted onboarding in 2.35 s in the capture run. Whole-app startup peak memory, screen-reader use, and a clean device remain open. Quick Recall was opened through the normal window creation path for the screenshot. Native global shortcut ownership remains a separate test.
- The build and optional transcription requirements scan flagged Pillow 13.0.0 ([Pillow advisory](https://github.com/python-pillow/Pillow/security/advisories/GHSA-rr9w-vmjp-9cg9)). Pillow is bundled through RapidOCR and FastEmbed. The advisory affects integer division/modulo in ImageMath. RecallX's own application code has no ImageMath call. The scan offered no fixed version and transitive reachability remains unverified.
- The npm production audit returned zero findings. Updating Axios from 1.21.1 to 1.23.0 within wait-on's existing semver range reduced the full audit from eight moderate and one high affected packages to seven moderate and one high. The remaining paths include semver pinned to the 7.7 range by Electron Builder, minimatch through Electron Builder and its universal packaging utility, and tar through Electron Builder and node-gyp. Patched minimatch and tar require a new major, and the compatible Electron Builder release supplies neither. Keep build inputs trusted and resolve or explicitly accept the residual risks before release. See [Axios](https://github.com/advisories/GHSA-26pv-57r2-4g6r), [semver](https://github.com/advisories/GHSA-rfgr-cjwv-66j6), [minimatch](https://github.com/advisories/GHSA-g3hv-75wg-m249) and [tar](https://github.com/advisories/GHSA-7c32-79xj-j3jp).
- The [Apache Tika security model](https://tika.apache.org/security-model.html) calls for isolating parsers for untrusted inputs. The prior Java 25 smoke established runtime detection only. Tika remains disabled by default and requires a separate consent flow.
- The authenticated API walkthrough also verified history deletion, backup, index reset, restoration of search and project membership, and persistence across local API restart. The original fictional file was unchanged. No prior product version is present in package history, and the configured GitHub repository had no tags at the preflight check. A historical upgrade remains unverified.

## Previous release checks

The earlier alpha evidence below is retained for comparison with the candidate audit above.

## Alpha quality continuation — 2026-12-13

- Added the synthetic search dataset and evaluator at `docs/benchmarks/alpha-search-evaluation.json` and `scripts/evaluate-search-quality.py`. The 30-document, 28-query fixture has separate train (20) and heldout (8) query splits. It contains manually authored relevance judgments, no-result queries, filename and typo queries, phrase/Boolean cases, filters, OCR/color metadata, and transcript text. The screenshot cases are OCR/color proxies and do **not** validate CLIP.
- The strict keyword baseline versus bounded relaxed fallback produced train P@5 .2333 → .2444, P@10 .1222 → .1278, recall@10 .8389 → .8667, MRR .8611 → .9167 and nDCG@10 .8367 → .8708. Heldout P@5 .1143 → .2000, P@10 .0571 → .1000, recall@10 .5000 → .8571, MRR .5714 → 1.0000 and nDCG@10 .5162 → .8895. False positives remained zero across the three labeled no-result queries. This is a small preliminary regression set, not representative relevance proof. Uncached p50 latency ranged 40–136 ms and p95 58–427 ms across the run; it is noisy and requires a larger repeatable benchmark before making latency claims. Full records are in `docs/benchmarks/alpha-search-results-2026-12-13.json`.
- `backend/recallx_api/storage.py` now applies a bounded OR fallback only after strict and typo-tolerant search miss on plain prose; results must match at least two useful query terms. Phrase and Boolean search remain strict. Focused search regressions pass (6 tests).
- Preferences now includes an About RecallX product version fetched from Electron `app.getVersion()`, aligned with `package.json` and the NSIS package. API implementation `0.3.0` remains an internal diagnostic version and is not used as the product version.
- Full regression passed: `npm run test:all` → Electron/renderer 11 passed; backend 120 passed, 1 skipped (Windows symlink privilege unavailable). `npm run build` and source syntax/whitespace checks passed.
- Fresh `npm audit --json` on 2026-12-13: 11 moderate, 1 high across 12 build/dev packages; `npm audit --omit=dev --audit-level=low --json`: zero. `npm explain` shows `tar` 7.5.24 only in the dev dependency graph through node-gyp/Electron Builder; `glob` 7.2.3 is under ASAR/temp utilities and `minimatch` 3/9/10 variants are in Electron Builder. High tar advisories include unsafe archive extraction (including path/symlink containment), resource exhaustion and parsing flaws; one describes PAX header path overwrite that could reach npm postinstall code execution. See [tar archive extraction DoS](https://github.com/advisories/GHSA-7c32-79xj-j3jp), [tar PAX injection](https://github.com/advisories/GHSA-mpg7-vg3p-wc3m), [glob ignore-path issue](https://github.com/advisories/GHSA-c6wh-w8c3-cv3g), and [minimatch amplification DoS](https://github.com/advisories/GHSA-g3hv-75wg-m249). This remains a build-host supply-chain risk if attacker-controlled archives reach those tools; no malicious archive was tested. `npm audit fix --dry-run` proposed no compatible changes; npm's selected Electron Builder remedy is a major downgrade to 25.1.0 and tar remediation crosses its declared major range. No override/downgrade was applied; validate a candidate update in a separate release branch and rerun packaging before release.
- The project venv does not include `pip-audit`. A temporary `uvx` run fetched the audit tool but both backend/transcription requirement checks stalled on their advisory service and were stopped without results. Last known Python result is zero known vulnerabilities on 2026-12-10; refresh that audit before public release.
- Fresh `npm run package:win` passed on Windows 11 x64. It rebuilt the frontend and PyInstaller backend, generated a license inventory with 562 dependency entries/256 license texts/zero metadata gaps, produced an unsigned 251,827,379-byte installer with SHA-256 `d1842b0f089ca94d5a4b624d97ec3db2aa197de7cdef8f81f2de12f2ea4dff11`, and passed packaged smoke (`MAIN LOADED`, `API OK 0.3.0`, `UI OK`). The temporary install-cycle script then passed install, API/UI smoke, same-version repair/relaunch, and uninstall while preserving separate user-data marker. This remains a same-version repair, not an old-version migration test.
- No semantic/CLIP/Whisper/Ollama inference or downloads were performed. Java compatibility detection was checked with the official Temurin 25.0.5.1+2 x64 JRE: SHA-256 verified as `3260a1b9899f30ac80d737daafc053042c525249f52d066101fbf81d78d73f25`; the JVM reported Java 25 LTS, and RecallX `legacy_office.detect_java()` returned `available: True` with `RECALLX_JAVA_HOME`. The temporary JRE was removed after the check. Tika is absent from the active app data; no optional parser install was initiated. Parser extraction/removal and native consent still need the manual synthetic-fixture check. Keep Tika disabled by default and exclude it from any public initial release until its same-user filesystem/network execution risk is isolated or explicitly accepted by release governance.
- `docs/PRIVATE_BETA_GUIDE.md` now gives testers a step-by-step checklist for all 15 feature groups, expected behavior, result recording, troubleshooting, privacy guidance and bug-report templates. Target-device checks, old-version upgrade, accessibility, real-model checks and Tika extraction remain required.

## Release blocker retest — 2026-12-10

### Version policy

`package.json` is the source of truth for the RecallX product version. Electron's `app.getVersion()`, Preferences → About RecallX, and the NSIS installer filename use that value. The backend reports FastAPI's internal API implementation version (`0.3.0`) only in local diagnostics; it is not the product or installer version. Current product/installer version remains `0.1.0`; no product version bump is made by this alpha work.

- Electron `45.5.0` initially exited with `2147483651` (`0x80000003`) only inside the managed Codex sandbox. On the same Windows 11 host outside that sandbox, Electron version probe, minimal Electron app, and packaged RecallX smoke all passed. The application issue did not reproduce; no Defender, firewall, or other security settings were changed. `scripts/diagnose-electron-startup.ps1` now reports this distinction from its probe results.
- Updated Electron to `45.7.0` and Electron Builder to compatible same-major patch `26.18.1`. Final installer: `release/RecallX-0.1.0-Windows-x64.exe`, 251,826,781 bytes, SHA-256 `3854b7d2ed579bf288c084c945c446209e168c6fd0a42ce307ad449dd1af75fc` (also in `release/SHA256SUMS.txt`). License inventory: 562 dependency entries, 256 distinct license texts, 0 manual metadata review gaps. The Windows NSIS installer and install → launch/API/UI smoke → same-version repair → relaunch → uninstall cycle passed outside the sandbox. This is not an old-version upgrade test; run the manual guide on the target laptop.
- Full backend suite on patched pytest: **119 passed, 1 skipped**. The skip is the Windows symlink privilege case (WinError 1314). Python `pip-audit` checks of `backend/requirements.txt` and `backend/requirements-transcription.txt`: **no known vulnerabilities**.
- `npm audit --omit=dev --audit-level=low`: **0 vulnerabilities**. Full npm audit: **11 moderate, 1 high**, all in dev/build dependencies (`electron-builder` transitive toolchain and `tar`). npm's suggested fix requires an Electron Builder major downgrade; the high `tar` fix crosses its major range. These were not forced without compatibility validation.
- Host has Oracle Java `23.0.1`; Java 23 is end-of-support ([Adoptium support schedule](https://adoptium.net/support/)). The Tika implementation accepts Java 17+, but use a currently supported LTS Java runtime for release testing and review Tika compatibility before enabling legacy Office extraction. Ollama executable is installed but no Ollama process was running during this check; no inference was run. CLIP/Whisper real-model checks remain pending.
- The final package was rebuilt after the code/dependency updates; release artifacts are ignored local outputs and are not committed or published. The installer is unsigned because no signing certificate is configured.

## Feature status

Status names follow the completion tracker. “Implemented — manual verification pending” means code and automated evidence exist for the stated portion; it does not mean the entire feature has passed acceptance.

| # | Feature | Status | Evidence and remaining acceptance |
|---:|---|---|---|
| 1 | Automatic File Indexing | Implemented — manual verification pending | Backend scanner/watcher suite covers core create/change/delete/move, ignore, partial access, restart and retry behavior. Verify network/removable volumes, permissions, locked files, packaged restart and resource use on Windows. |
| 2 | Quick Recall | Implemented — manual verification pending | Shortcut policy and keyword-first/semantic fallback tests pass. Verify real global shortcut conflicts, keyboard focus, window lifecycle, multi-monitor behavior, preview and Explorer actions. |
| 3 | Advanced Search | Implemented — manual verification pending | Query/filter/ranking/cache tests pass. The 2026-12-13 synthetic labeled evaluation is recorded below. Earlier 100k benchmark's 2.3% recall@100 is only its 100-return cap divided by 4,348 known relevant files, not a quality ranking measurement. UI combinations, persisted feedback and real-library relevance remain open. |
| 4 | Memory Search | Offline fixture verified | Keyword and real BGE semantic/hybrid retrieval ran on a labeled fixture. Vague-query and no-answer behavior on representative libraries still need acceptance. |
| 5 | Universal File Preview | Partially implemented | Supported text, PDF, image/media and Office extraction paths exist with parser bounds and source references. Format-by-format fidelity, malformed/encrypted media, large-file behavior, accessibility and Windows visual review remain open. |
| 6 | Screenshot Intelligence | Implemented — real-model verification pending | OCR, perceptual similarity, color and optional pinned CLIP artifacts are implemented. CLIP weights were not exercised; evaluate labeled queries, cancellation, resource use and persistence on Windows. |
| 7 | Personal Knowledge Graph | Implemented — manual verification pending | Evidence-based graph generation, bounded results, cache and export shape have automated coverage. Check keyboard/pointer use, large graph responsiveness and export on Windows. |
| 8 | Automatic Project Discovery | Implemented — manual verification pending | Saved curation, persistence and membership recovery have backend tests. Check curation/restart workflows and clustering quality on a real library. |
| 9 | Memory Time Machine | Implemented — manual verification pending | Observed move pairing, retention and privacy behavior have tests. Verify watcher ordering, navigation, network/removable roots and history expectations on Windows. |
| 10 | Document Version Intelligence | Implemented — manual verification pending | Exact/near duplicate and group APIs are implemented. Verify grouping persistence, comparison correctness, keyboard access and false-positive review on Windows. |
| 11 | Digital Declutter | Implemented — manual verification pending | Sensitive-path filtering and indexed identity checks exist; cleanup only uses OS Recycle Bin and per-file confirmation. Verify Recycle Bin/restore, locked files, race behavior, cancel and partial failures on Windows. |
| 12 | Memory Rediscovery | Implemented — manual verification pending | Deterministic tests cover stale references, explanations, diversity, saved-project evidence and local pause/dismiss. Relevance and persistence need review with a real library. |
| 13 | Ask Your Files | Local-model smoke passed | Actual streaming, a correct source citation, folder/project scoping, cancellation and conversation deletion across renderer reload passed on a synthetic fixture. The longer project comparison returned insufficient evidence. Target-device quality and citation navigation remain open. |
| 14 | Additional Content Support | Partially implemented | Bounded extraction and one upstream `.doc`, `.ppt`, `.xls` smoke fixture each passed under Tika 4.3.0 on Java 23. Java 25 LTS detection passed, but Tika was not installed/tested against Java 25 in this continuation. Tika is opt-in, its same-user filesystem/network risk is disclosed in Privacy Center, and it is not OS-isolated. Do not describe it as sandboxed. |
| 15 | Dashboard and User Experience | Implemented — manual verification pending | Dashboard uses local report/category totals, recent indexed files, pins, saved projects, search history, rediscovery results, live index status and local Ollama status; sample content is labeled fictional. Onboarding is eight steps, skippable/persisted, explains optional AI and links to folder setup, indexing preferences and first search. Screen-reader, full keyboard/focus, contrast, reduced-motion, resizing and interaction review remain. |

No arbitrary completion percentage is assigned. No feature is marked “Verified complete” because its full acceptance criteria include target-environment checks that have not been evidenced here.

## Earlier alpha verification

- Final `npm run test:all`: Electron/renderer **11 passed**; backend **119 passed, 1 skipped**. The skipped symlink-retarget fixture could not create a Windows symlink because the environment denied the required privilege (WinError 1314); the reparse/symlink refusal path remains manually unverified on Windows.
- `npm test`: **11 passed**. `package.json` now provides canonical `test`, `test:backend` and `test:all` commands; the Windows backend runner uses a shell wrapper because direct Node-child execution triggers a native `_sqlite3` DLL initialization failure in this environment.
- `npm run build`: passed after Dashboard, onboarding, privacy disclosure, and storage category changes.
- `python -m compileall -q backend/recallx_api`, `node --check electron/main.cjs`, `node --check electron/preload.cjs` and `git diff --check`: passed.
- Existing Windows synthetic benchmark (`docs/benchmarks/milestone1-2026-12-08.json`): staging/indexing 1,000 plain text fixtures took 4.0 s (250 files/s); 10,000 took 74.9 s (134 files/s), with 78.6 MB peak working set at 10k. This does not include OCR, image extraction, semantic indexing, removable/network drives, or user documents.
- Existing SQLite query benchmark: 100k synthetic files returned 100 results in 93.9 ms uncached and 7.0 ms cached. Its 4,348 known relevant files exceed the API's 100-result cap, so maximum recall@100 is 2.3%; this does not diagnose ranking. New synthetic labeled evaluation: 30 documents, 28 queries, train/heldout split. Bounded fallback increased heldout recall@10 from .5000 to .8571 and nDCG@10 from .5162 to .8895 with zero false positives across three no-result queries. The sample is small and synthetic; p50/p95 were noisy, 40–136/58–427 ms uncached. See `docs/benchmarks/alpha-search-results-2026-12-13.json` and do not extrapolate.
- Existing one-run Tika smoke check on Windows 10.0.26200 / Java 23.0.1 / Tika 4.3.0: `.doc` 2.13 s, `.ppt` 1.72 s, `.xls` 1.72 s. One small upstream fixture per format is not a stress or security test.
- Live Ollama, CLIP inference and transcription model evaluation: **not run**. Model tests in the backend suite use mocks unless explicitly stated otherwise.
- Initial `npm run package:win` and packaged smoke attempts failed inside the managed sandbox (NSIS resource network access, then Electron `2147483651`). Both issues were retested outside the sandbox and passed; see the release blocker retest above.
- `npm audit --omit=dev --audit-level=low`: **0 vulnerabilities**. Full npm audit: **11 moderate, 1 high** in development/build dependencies. `pip-audit` reported no known vulnerabilities in either Python requirements file.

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

1. Run the documented Windows workflows on the target laptop, including watcher behavior, Quick Recall, Recycle Bin, clean standard-user install, old-version upgrade, and data retention.
2. Complete screen-reader, keyboard-only, focus restoration, reduced-motion, contrast and resizing checks; add UI automation/accessibility checks where practical.
3. Run real CLIP, faster-whisper and Ollama workflows with labeled fixtures; record quality, resources, cancellation and restart behavior. A mock is not evidence of inference quality.
4. Decide the public-release policy for unsandboxed optional Tika. Keep Tika disabled and exclude it from the initial public build until its same-user filesystem/network access is isolated or formally accepted. Repeat the manual parser checklist using supported Java 25 LTS (Temurin or another supported distribution); Java 23.0.1 is out of support and the packaged app does not bundle Java.
5. Resolve or explicitly accept the remaining build-tool and Python dependency findings listed in the candidate audit. Validate any out-of-range dependency upgrade before adoption.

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
