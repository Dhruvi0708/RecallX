# RecallX Milestone 1 Windows Manual Test Guide

This guide also includes pending real-model checks for Milestone 2 and project/time-machine/version integration checks for Milestone 3. The automated model-verification script never downloads models; install them only through RecallX's consent flow first.

Run these checks on the Windows laptop that will run RecallX. Automated backend and renderer tests do not verify native shortcut ownership, Explorer actions, removable/network filesystem notifications, or the packaged installer. Use a temporary test library with synthetic files only.

### Release smoke status

On the development Windows 11 host, the current x64 NSIS installer passed install, first launch, API/UI smoke, same-version repair/relaunch, and uninstall while retaining separate user data. The earlier Electron `0x80000003` exit occurred only in the managed Codex sandbox; it passed outside that sandbox. Repeat sections 1, 2–4, 7–9, 11–14, the accessibility section, and the uninstall/upgrade section on the target laptop. The same-version repair check is not a substitute for upgrading from an older release. Use the patched `release/RecallX-0.1.0-Windows-x64.exe` only after rebuilding and checking `release/SHA256SUMS.txt`.

## 1. Install and launch

1. From the project root, run `npm run package:win` on a Windows x64 machine.
2. Confirm the command finishes with an NSIS installer and checksum in `release/`.
3. Run `RecallX-0.1.0-Windows-x64.exe`, install for the current user, then launch RecallX from the Start menu.
4. Confirm the app window opens, the local API shows healthy in Preferences, and no startup error appears.
5. In Task Manager, note RecallX CPU and memory after it has been idle for 60 seconds. Record Windows build, CPU, RAM, and whether Windows Defender or other scanning is active.

**Expected:** the installed app opens with the current UI, health is available, and idle CPU settles close to zero. **Failure:** installer cannot launch, health remains unavailable, repeated CPU activity continues while idle, or the app exits. Check `%LOCALAPPDATA%\RecallX\logs\main.log` and `api.log` for bounded startup and backend diagnostics, and `%LOCALAPPDATA%\RecallX\crashes` for local crash dumps. Crash uploads are disabled. Redact private paths and tokens before sharing logs; never share `local-api.token`.

## 2. Build a disposable indexing fixture

1. Create `%USERPROFILE%\Documents\RecallX-M1-Test\alpha` and `beta`.
2. Create at least 20 `.txt` or `.md` files with unique phrases, including `violet-cascade-731`, and several nested folders.
3. Add one unsupported `.exe` placeholder containing plain text (do not execute it), one empty supported text file, and one filename with spaces and non-ASCII characters.
4. Add `.recallxignore` with `beta/` and `*.tmp`; create a matching file under `beta` and a `.tmp` file.
5. Add the parent fixture folder in RecallX and wait for indexing to finish.

**Expected:** supported files appear once, unsupported files are counted but not indexed, ignored files stay absent, progress reaches complete, and `violet-cascade-731` is searchable. Check scan summary counts against the fixture. **Failure:** ignored data becomes searchable, progress remains stuck, files are duplicated, or indexing reports completion while fixture files are missing. Restart RecallX and inspect scan state again.

## 3. Incremental changes and recovery

1. Search for `violet-cascade-731` and note its result.
2. Edit that file to replace the phrase with `cobalt-orbit-842`; save and wait up to 10 seconds.
3. Create a new file containing `new-file-event-193`; wait and search for it.
4. Rename the edited file, then move it from `alpha` to `beta`; verify the old entry disappears and the new indexed location follows the ignore rule.
5. Delete the new file and verify it disappears from results.
6. Change `.recallxignore` to remove `beta/`, then add a new file under beta; confirm it becomes searchable. Add `beta/` again and confirm the content is removed.
7. Close RecallX during a scan, add another file, relaunch, and wait for watcher reconciliation. Confirm there is one current result and no abandoned partial record.
8. If available, briefly deny read permission to a nested folder or hold a supported file open with an application that blocks reads. Scan again, restore access, and verify inaccessible content does not erase the prior committed result. Then save/close the file and confirm a later watcher retry updates it.

**Expected:** create/modify/delete/rename/move and ignore-file changes converge without duplicate results; restarting leaves a consistent index; a transient unreadable item does not destroy its last good indexed content. **Failure:** stale search results persist after 10 seconds and restart, a moved/renamed file appears twice, or a scan removes an inaccessible subtree. Check the folder watch toggle, file permissions, ignore pattern path separators, and local data directory before retrying.

## 4. Search behavior

Use synthetic fixture files and check:

1. Keyword query `cobalt-orbit-842` returns the changed file with the matching text highlighted and a usable source path.
2. Phrase query `"quarterly budget review"` finds a document containing those consecutive words; a document containing the words separately should not match the phrase.
3. Boolean `alpha AND beta`, `alpha OR beta`, and `alpha NOT beta` produce the expected subsets. If the UI offers no explicit Boolean syntax help, record the exact query and observed output.
4. Deliberately misspell a known term and confirm typo assistance/relevant results are offered.
5. Combine file type/category and date or size filters, then add a folder scope. Confirm all constraints narrow results together and clearing one constraint restores only that dimension.
6. Open a result preview, follow its source reference, and use any available relevant/not relevant feedback action. Repeat the query and confirm feedback is retained or affects ordering as designed.
7. Modify or remove a matching file and immediately repeat the exact query; the old result must not remain from cache.

**Expected:** exact phrase and Boolean behavior, combined scope/filter behavior, readable snippets and source references, and no stale result after an index mutation. **Failure:** query syntax produces a server error, a result violates an active filter, an inaccessible source opens silently as another file, or feedback disappears after restart. Capture the query, filter state, and anonymized result names.

## 5. Quick Recall and native actions

1. Open Preferences and set a global shortcut that is not in use; save it and verify the window opens with that key combination from another application.
2. Set a shortcut currently registered by another application, if available. Confirm RecallX reports the conflict and the previously working RecallX shortcut continues to open the window.
3. In Quick Recall, use only the keyboard to focus the search box, enter a known keyword, move through results, open a preview, and dismiss/close the window. Repeat using semantic wording if semantic indexing is available; test a keyword query while it is unavailable to verify fallback.
4. Use open, reveal in Explorer, and copy path actions on a harmless fixture file. Confirm each action targets the selected result.
5. Open and dismiss Quick Recall 20 times. Check Task Manager after the last close and after 60 idle seconds for windows/processes accumulating or CPU remaining high.
6. Quit and restart RecallX; confirm the saved shortcut remains usable.

**Expected:** shortcut conflict does not silently disable the previous shortcut; keyboard focus and selection are visible; preview and file actions act on the selected result; repeated opens/closes do not accumulate windows. **Failure:** shortcut opens multiple apps, focus becomes trapped, opening/revealing targets a different file, or closing Quick Recall leaves persistent high CPU/memory growth. Check Windows Settings/PowerToys/other launcher shortcut conflicts and RecallX Preferences.

## 6. Large, network, and removable libraries

1. For a large-library check, generate a disposable tree with at least 10,000 small text documents. Record scan time, file count, errors, process RSS/working set before and at peak, and a representative search latency.
2. Run the same check against a removable USB drive. Eject only after stopping the scan and pausing/stopping its watch. Reconnect and confirm the folder recovers without duplicate rows.
3. If available, use a mapped network share with a disposable test tree. Index, disconnect the share, restart RecallX, reconnect it, and confirm the app remains responsive and reconciles when the path returns.
4. Do not use production or personal libraries for stress testing. Remove the temporary indexed folders through RecallX after recording results.

**Expected:** the app stays responsive, does not delete unseen content merely because a share is offline, and reconciles after reconnect. **Failure:** repeated full scans occur while offline, the UI freezes, or duplicate rows appear after reconnect. Record filesystem type, connection type, error counts, and timings; watcher behavior differs across SMB, USB, FAT/exFAT, and NTFS.

## 7. Optional local image search and transcription

These features are optional. Use synthetic sample images and a short, non-sensitive audio/video clip. Model downloads are initiated only by the Privacy Center action and its native confirmation dialog. The standard installer does not bundle faster-whisper; a separately built transcription-enabled package is required. The app must reject incomplete or hash-mismatched model files.

1. Open Privacy Center and confirm image search reports the approximate model download size, local storage path, and MIT license.
2. Select **Enable image search**. In the native confirmation, inspect the size and privacy explanation, then cancel once. Confirm no model files appear in `%LOCALAPPDATA%\RecallX` and the status returns idle.
3. Start it again and accept. Confirm download bytes change, indexing counts advance, and Cancel stops the task without the app freezing. Search for a simple visual description of one fixture image; if quality is poor, record the query and returned files instead of treating it as a pass.
4. Remove the local image models. Confirm its cache is removed and keyword/OCR search still works. Rescan or add an image while image search is enabled and confirm the watcher refreshes the image embedding without starting another model download.
5. Confirm transcription clearly reports the optional runtime is unavailable in this build. Do not treat the disabled action as transcription functionality passing.
6. With a transcription-enabled package, repeat the explicit cancel/accept checks for the approximately 78 MB multilingual tiny model. Interrupt one accepted download and confirm it is not shown as installed. Transcribe a short fixture with known speech; confirm text is searchable, transcript timestamps are clickable and seek playback, a modified media file loses the stale transcript, and removal restores the pre-transcription extracted text.
7. Repeat in offline mode. Existing downloaded models may be used locally; a missing model must not start a network request. Disconnect the network during a confirmed download and verify a clear retryable error and no broken database/index state.

**Expected:** no download occurs before explicit confirmation; progress and cancellation are responsive; actual model weights pass integrity checks; media and images never leave the device; removal clears derived data while preserving original files. **Failure:** a cancel still downloads, a model silently pulls while scanning, the local path is outside the app-data directory, hashes fail without a clear error, or model removal alters originals. Attach the visible status and redacted app logs; do not attach personal files or model cache contents.

## 8. Knowledge graph and project discovery

1. Index at least six non-sensitive documents across three folders. Put a shared company/product name and a shared topic in two or more files, and leave one file unrelated.
2. Open Discover → Knowledge graph. Confirm related files have edges with a hover explanation naming the shared entity/topic, while the unrelated file remains unconnected unless it has its own evidence.
3. Filter by a shared entity, then by a topic, folder, and date. Confirm the visible nodes and edges narrow together; keyboard-focus a node and press Enter to open its file.
4. Pan and zoom, reset the view, export the visible graph JSON, and confirm it includes node metadata, entity/topic labels, relationship reasons and confidence, but no document text.
5. Open Project Discovery. Save and rename a suggested workspace, pin it, change membership, merge or split a saved workspace, restart RecallX, and confirm names, pins and membership persist. Add another related document and check that the suggested cluster retains its identity.
6. With activity tracking enabled, rename a file within one watched folder and move another file between its subfolders. Confirm each appears as one “moved” event showing both the previous and current relative paths; then disable tracking and confirm no new events are recorded.
7. Create two separate watched roots. Move a unique small document from the first root into the second while RecallX is running. Confirm the activity timeline records one move with both root-relative paths, regardless of whether the destination appears before the source deletion. Repeat with two identical copies already indexed; RecallX should keep ambiguous create/delete events instead of claiming a move.
8. Save a workspace, exclude one file, pin and rename it, then restart RecallX and refresh Project Discovery. Confirm the settings remain, newly indexed cluster files join unless excluded, and a uniquely matching file moved between watched roots remains attached. Delete one member and confirm it is reported as missing rather than opening a different file.

**Expected:** graph links are explainable, saved workspace curation remains after restart and rediscovery, in-folder moves appear as one event, and cross-root moves pair only when a unique content hash supports the match. **Failure:** unrelated files appear linked without evidence, graph filters leave orphan edges, keyboard activation fails, export contains document bodies, a new member resets a saved project identity, or unambiguous cross-root moves remain split after the watcher queue settles. Record only synthetic filenames and screenshots.

## Result template

- Date / RecallX version / Windows build:
- CPU / RAM / filesystem:
- Installer and launch: Pass / Fail (notes):
- Indexing, rescan and interrupted recovery: Pass / Fail (counts/time):
- Search and cache freshness: Pass / Fail (queries):
- Quick Recall and native actions: Pass / Fail (notes):
- Large library / USB / network share: Pass / Fail / Not available (sizes, time, RSS):
- Document previews (PDF / Office / image / media): Pass / Fail / N/A (notes):
- Quick Recall shortcut, keyboard navigation, open/reveal/copy: Pass / Fail (notes):
- Directory move recovery and saved-project persistence after restart: Pass / Fail (notes):
- Recycle Bin test with disposable duplicates and restore: Pass / Fail (notes):
- Privacy Center, Tika disabled-by-default and opt-in/reset behavior: Pass / Fail (notes):
- CLIP / faster-whisper / Ollama real-model checks: Pass / Fail / Not installed (model + result):
- Accessibility (keyboard, Narrator, focus, scaling, reduced motion, contrast): Pass / Fail (notes):
- Installer first launch / backend health / restart / upgrade / uninstall: Pass / Fail (notes):
- Logs or screenshots (redacted):

## Milestone 2 and 3 real-device checks

1. Create a labeled, non-sensitive screenshot set with at least 20 images and one natural-language query per expected image. In RecallX Privacy Center, explicitly install the CLIP model. From the project root run:

   ```powershell
   backend\.venv\Scripts\python.exe scripts\verify-local-models.py --image "C:\path\to\fixture\one.png" --image "C:\path\to\fixture\two.png" --pair "the expected subject::one.png" --pair "the second expected subject::two.png"
   ```

   Record the complete JSON output, CPU, RAM and device. Check that `verified` is true, the correct image ranks first for each labeled query, and load/inference latency and peak RSS are acceptable for the device. This script verifies local model inference only; the UI search path must also return the expected indexed files and source references. Do not include private screenshots in shared logs.

2. For speech, build/use the transcription-enabled Windows package, explicitly install the model in Privacy Center, then run with a short fixture and manually checked UTF-8 transcript:

   ```powershell
   backend\.venv\Scripts\python.exe scripts\verify-local-models.py --audio "C:\path\to\fixture\speech.wav" --reference "C:\path\to\fixture\reference.txt" --expected-first-start 1.2
   ```

   Record `word_error_rate`, first-segment timestamp error, duration, inference time, real-time factor and peak RSS. Compare with the known transcript; do not count successful model loading alone as accurate transcription.

3. In a disposable library, verify project cards show recent changes for their current files after a rename and after moving a member to another selected folder. Save, pin, rename, split, merge, exclude/include files and restart the app; verify SQLite-backed curation is restored and unique-hash member references reconnect. Generated suggestion clusters are recomputed from the current index rather than stored as managed records.

4. In Versions, compare two known versions and one unrelated similar-text document. Confirm exact and probable relationships are labeled distinctly, side-by-side text opens, manually grouped files remain grouped after restart, removing a group member works, and a missing file is identified instead of opened. Move a file inside a watched folder and verify the observed path pair is accurate.

5. Exercise imported-content requirements only if an import UI is available in the build. Verify the managed import workflow with a disposable browser bookmark export, one EML with a small TXT attachment, and an MBOX containing a duplicate Message-ID. Confirm preview metadata, nested bookmark folders, duplicate warnings/skips, searchable titles/URLs and email fields/attachment text, scan progress/cancellation, and collection removal. Confirm the source files remain unchanged and RecallX does not browse browser profiles or visit URLs. Corrupt or oversized sources should show a clear error without partial records.

## Optional legacy Office parser (Tika)

The app now offers Apache Tika 4.3.0 as an optional, explicitly consented local component for `.doc`, `.ppt`, and `.xls`. Java 17+ must already be installed; RecallX does not bundle Java or download Tika automatically. Follow the installation, removal, integrity, and security steps in [`docs/TIKA_OPTIONAL_COMPONENT.md`](TIKA_OPTIONAL_COMPONENT.md). The previous evaluation is historical and superseded. For the current-LTS compatibility check, use a supported Java 25 LTS x64 JRE (for example, Eclipse Temurin), set `RECALLX_JAVA_HOME` to the JRE directory containing `bin\java.exe` if RecallX does not find it, restart the app, and verify that Privacy Center reports Java available before installing Tika. Record the exact distribution, version, architecture and `java -version` output. Do not install Java system-wide solely for this test if a portable approved JRE is available.

1. In Privacy Center, confirm parsing starts disabled and legacy filenames/metadata remain searchable. Inspect the displayed version, Apache license, SHA-512 and disk requirement. Cancel installation once and confirm nothing installs. Then install Tika with Java 17+ available; verify installation alone leaves extraction disabled.
2. Click **Enable for trusted files**. Cancel the native warning once and verify parsing stays off. Accept it only for disposable trusted `.doc`, `.ppt`, and `.xls` fixtures; confirm their content is searchable. Disable parsing and confirm extracted text is cleared from search while filenames, metadata, and originals remain intact. Restart and verify the disabled state persists.
3. Try a corrupt file, a locked file and a file over the configured limit. Confirm a bounded error, no app hang, and no loss of a previous committed index record. Cancel an active extraction and confirm it stops.
4. Failure conditions: parsing starts before separate opt-in; a mismatched checksum installs files; a parser hangs beyond timeout; output grows without bound; names/metadata disappear when parsing is disabled; disabling leaves extracted text searchable; removal proceeds during active extraction; or the app implies network isolation that the OS has not enforced.

## Directory move recovery

In two disposable watched folders, index a nested directory with at least three files, save some file IDs in a workspace, then move the directory within one root and across roots. Wait for the watcher queue to settle and confirm each unchanged file retains its ID and workspace membership, appears at the new path, and produces one move activity. Add a new file under the destination and confirm it is indexed. Repeat with an inaccessible destination subfolder and with one changed-content file: inaccessible old references must be retained, while changed content must not be falsely assigned an old ID. Restore permissions and confirm a later reconciliation converges. Check failure logs for paths and actionable errors, without document contents.

## Declutter, saved-project answers, and answer notes

In a disposable library, review sensitive-looking-path warnings and confirm those paths are never offered as cleanup candidates. For an exact duplicate group, move one explicitly selected extra copy to the Recycle Bin, verify the confirmation names the exact path, then use Explorer to restore it and acknowledge restoration in RecallX. Locked/deleted files and a path changed while the confirmation is open must fail safely.

In Ask Your Files, choose a saved project, ask about a fact that exists only in that project, and verify every citation points to a member. Try an empty project and a stale project selection; neither may silently broaden to the full library. Cancel a long answer and confirm it is not saved as a completed turn. Edit, export, and delete an answer note, then restart and verify the expected local persistence.

## Productivity and dashboard polish

1. In Declutter, confirm storage totals match the privacy report, category totals are labeled, and category/sort controls change the visible candidate list. Select several candidates and choose **Review selected files**. Each file must produce its own Windows confirmation with the exact current path. Cancel any confirmation and verify the remaining candidates are untouched. Failure: one approval moves multiple files, the kept exact copy is actionable, a sensitive path appears, a file changed since indexing is recycled, or a failed Recycle Bin operation is reported as success.
2. Check the dashboard's indexed file count/bytes, saved searches, recent searches, folder/index status and optional answer-model status against the Privacy Center and current local UI. Empty or unavailable values must show `—`/a connecting state instead of fabricated zeroes. Start a scan and confirm status changes to working; finish and confirm it returns to ready.
3. In Privacy Center, pause rediscovery and restart the app. The Discover page must remain paused; pins and activity history must remain intact. Dismiss an On This Day, forgotten, connection and weekly card; refresh/restart and confirm each dismissal stays hidden. Toggle recommendations back on. Weekly picks should explain their local evidence and diversify across folders where candidates allow it. No file missing from the index should be recommended.
4. Check Ollama states separately: absent, installed but stopped, running with no models, and running with multiple models. Refresh after starting Ollama. Select only an installed model and confirm the selection persists after restart. Attempt a download, cancel the native confirmation, and verify no pull job starts; accept only after reviewing storage requirements. This environment had no Ollama process/service, so this remains a manual real-model check.
5. Delete a named Ask Your Files session and confirm it is removed after restart; cancel the deletion confirmation once and confirm the session remains. Check answer citations for actual retrieved source files and any available page/slide/sheet/timestamp references.

## Tika isolation limitation

The current optional Java parser still runs with the RecallX backend user's Windows token. The app does not add firewall rules or claim OS-enforced network denial. Until the native AppContainer launcher described in `docs/TIKA_SECURITY_REVIEW.md` is implemented and verified, use optional Tika only for trusted files. Do not treat a Windows firewall rule applied to the whole RecallX/Java installation as a substitute for per-process isolation unless an administrator explicitly owns that policy change.

## Real model evaluation

1. For video-frame retrieval, explicitly install CLIP through Privacy Center and index the fixture. Use a short video with visually distinct scenes (for example a beach, then a red vehicle, then a forest); set the frame interval to 5 seconds. Search each scene in ordinary Search, open the video result, and confirm the player seeks to the returned `Frame at mm:ss`. Change the interval to 20 seconds and confirm the setting persists and videos reindex. Cancel during a large video and confirm the job stops without retaining partial embeddings. Modify the source video and confirm the old frame result disappears until it is reindexed. Record fixture duration, interval, number of frames, query/top result, latency, CPU and peak RSS. Synthetic embedding tests do not establish retrieval accuracy.

## Clean install, upgrade and uninstall

Run each command on its supported native Windows architecture, one at a time, and retain the full console output and checksums:

```powershell
npm run package:win
npm run package:win:transcription
npm run package:win-arm64
```

Use a clean standard-user Windows profile/VM with no Node.js or Python installed. The x64 packaging commands should produce the NSIS installer, an unpacked app directory under `release/`, a backend executable and checksum file. Install the standard x64 installer, launch from Start menu, index a disposable fixture, quit and relaunch, and confirm the same index/settings remain. Install the transcription-enabled build separately and verify its optional runtime state; do not infer transcription success without a real short speech fixture and explicit model download. ARM64 requires an ARM64 Windows host.

For upgrade behavior, install an older test build in that disposable profile, create a small index and a local preference, then install the candidate over it. Confirm user data is preserved and the API/schema migration completes. For uninstall, record whether `%LOCALAPPDATA%\RecallX` remains; confirm uninstall removes program files/shortcuts while preserving the user library unless a separate in-app reset was explicitly requested. Repeat install/start/restart/uninstall once with no prior user data.

**Expected:** packaged Electron loads the renderer, starts the bundled API, logs a successful health marker, and reaches the main window; no manual Node/Python install is needed. **Failure:** executable exits before the first window, backend health times out, bundled resources are missing, upgrade loses data, or uninstall silently deletes the local index. Inspect app `main.log`, `api.log`, crash metadata and the packaging smoke log. This clean-machine workflow is a release gate; the earlier packaged launch failure remains unresolved until this passes.

## Electron startup diagnosis and automated acceptance runner

From a regular PowerShell session on the Windows laptop, run:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/diagnose-electron-startup.ps1
```

The report records OS/build/architecture, Electron and builder versions, PE architecture, file versions, SHA-256 hashes, Authenticode status, Electron `--version`, a temporary minimal Electron launch marker, packaged startup, and Windows crash-event metadata where permissions allow. It does not collect document contents, full event messages, secrets, or modify Defender/firewall settings. Review the generated `release/electron-diagnostics-*` output before sharing it.

Use the acceptance runner for checks one at a time:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task tests
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task build
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task health
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task smoke
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task package
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task transcription-package
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task audit
```

The health task starts a loopback-only backend against a temporary database with a random token and removes that temporary directory after shutdown. The package tasks may download only dependencies from configured official package sources; do not use mirrors. `-Task smoke` requires an existing unpacked candidate. `-Task transcription-package` requires the optional `faster-whisper` runtime already installed in `backend/.venv`. The audit task reports package-index errors; it does not treat DNS failures as a clean audit. Manual UI work below remains a separate user interaction.

For offline model evaluation after installing models through RecallX's explicit consent flow, use labeled, disposable fixtures:

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task models -Image .\fixtures\beach.png -Image .\fixtures\forest.png -Pair 'a beach::beach.png' -Pair 'a forest::forest.png'
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task models -Audio .\fixtures\known-speech.wav -Reference .\fixtures\known-speech.txt -ExpectedFirstStart 0.42
powershell -NoProfile -ExecutionPolicy Bypass -File scripts/windows-release-check.ps1 -Task models -OllamaModel qwen2.5:3b
```

These checks never download weights. The Ollama command checks real loopback inference only; Ask Your Files retrieval scopes, citations, insufficient-evidence handling, cancellation, saved-project conversations and prompt-injection behavior must still be exercised in the app.

## Accessibility and visual checks

On each major page (Dashboard, Search, Folders, Discover tabs, Timeline, Collections, Privacy Center, onboarding, preview and confirmation dialogs):

1. Use Tab/Shift+Tab only. Confirm every interactive element is reachable, focus is visible, and tab order follows the page visually. Use Enter/Space to activate controls and Escape to close a dialog where expected; confirm focus returns to the control that opened it.
2. Use Narrator. Confirm landmarks, headings, dialog names, form labels, button purposes, loading/error announcements and result counts are understandable without relying on color or icon shape.
3. Check light and dark themes at 100%, 150% and 200% Windows text scaling and at 800×650 minimum app size. Confirm no clipped controls, hidden actions, horizontal page overflow or unreadable text.
4. Enable Windows **Settings → Accessibility → Visual effects → Animation effects: Off** and confirm transitions remain usable. Check contrast for muted/help/error text and keyboard focus against both themes.

Record each page and result. Any unreachable action, focus trap/loss, unnamed control, clipped content, or meaning conveyed only by color is a failure. There is no automated DOM accessibility suite in this repository yet; the manual assistive-technology pass is required.
