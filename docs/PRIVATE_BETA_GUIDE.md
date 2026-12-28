# RecallX private alpha / beta testing guide

This guide is for a private, local-only evaluation. Use synthetic or disposable files. Do not use confidential, regulated, or irreplaceable documents in the alpha build.

## Install and first launch

1. Obtain the installer directly from the project owner. Check its SHA-256 against the matching `release/SHA256SUMS.txt` from the same build. Never install an executable with a missing or mismatched hash.
2. The current product version is shown in Preferences → About RecallX and is also the installer version. Close any older RecallX process before installing. Use a standard Windows user account; administrator rights and manually installed Node.js/Python are not required for the packaged build.
3. Windows may warn that the installer is unsigned. RecallX has no signing certificate. Cancel if the file did not come directly from the project owner or its checksum differs; do not disable Defender or lower SmartScreen settings.
4. Start RecallX from the Start menu. Confirm the service indicator becomes ready. Add one disposable test folder and wait for indexing to complete.
5. The current tested configuration is Windows 11 x64. Other Windows editions and ARM64 packages have not passed this private-alpha acceptance workflow. Keep at least 1 GB free for the base app/index, plus space for your indexed content and any optional AI models.

The current product/installer version is `0.1.0`. The maintainer's verified candidate and its matching checksum manifest are in `release/candidate/`. Regular local builds write to `release/`. Get both files from the same build.

## Test record

- Tester / device label (no personal name required):
- Date and time:
- RecallX product version (Preferences → About RecallX):
- Installer SHA-256:
- Windows edition / version / build / architecture:
- CPU / RAM / free disk space:
- Offline mode / theme / display scaling:
- Optional runtimes/models already installed (CLIP, Whisper, Ollama, Java/Tika):

For each feature, write the observed result and mark exactly one of Pass, Fail, or Not run. A test is not a pass just because the app compiles or opens.

## Feature checklist: all 15 features

### 1. Automatic File Indexing

**Setup:** Create `%USERPROFILE%\Documents\RecallX-Alpha\Indexing` with 12 synthetic `.txt` files, a nested folder, `ignore-me.tmp`, and `.recallxignore` containing `*.tmp`.

**Steps:** Add the folder in RecallX. Search `alpha-marker-731`. Edit one file to use `alpha-marker-842`; create a new file with `new-file-marker-193`; rename and move one file into the nested folder; delete another; restart RecallX during a scan once and wait for recovery.

**Expected:** Progress reaches complete; new content appears; replaced/deleted content disappears; moved files appear once; the ignored `.tmp` content is not searchable; restart converges to one current index entry without losing unaffected records.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 2. Quick Recall

**Setup:** Index at least three synthetic files with distinct phrases.

**Steps:** Open Preferences, note the displayed shortcut, save a different valid shortcut, invoke it from another application, type a query, navigate results with arrow keys and Enter, close with Escape, reopen, then restore the original shortcut.

**Expected:** The global shortcut opens reliably, focus lands in the query field, keyboard navigation opens the chosen result, Escape closes the window, and shortcut conflicts report a useful error without breaking the previous shortcut.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 3. Advanced Search

**Setup:** Use at least 10 synthetic files across two folders, two file types, and different modification dates.

**Steps:** Try an exact filename, partial filename, quoted phrase, Boolean query, one-letter typo, date range, type/extension filter, folder scope, and a combined text + folder + date filter. Rate one result useful and another not useful, then repeat the rated query.

**Expected:** Matching items appear with useful snippets/source references, filters combine, typo feedback offers a close spelling when available, no-result searches stay empty, and feedback affects the repeated query without permanently pinning an unrelated result.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 4. Memory Search

**Setup:** Index synthetic files with descriptions that use different words for related ideas (for example, “slow onboarding” and “setup took too long”). First test with semantic search disabled; only enable/download a model if you separately choose to consent.

**Steps:** Search with an exact phrase, then with a remembered description rather than copied words. Repeat after semantic indexing only if the local model is already installed or you consent to RecallX's download prompt.

**Expected:** Keyword search works without a model. With a ready model, semantically related results appear and are labeled with their match reason. Note misses, irrelevant matches, and differences between keyword and semantic modes.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 5. Universal File Preview

**Setup:** Use small synthetic TXT, PDF, PNG/JPG, CSV/XLSX, DOCX, PPTX, and a short WAV/MP4 if supported by the installed build.

**Steps:** Open each result, move between pages/slides where navigation is offered, try text search highlighting, audio/video playback controls, close the preview, and reopen the same item after app restart.

**Expected:** Supported files show a readable preview with the right source/page reference. Unsupported, corrupt, encrypted, or oversized examples show a clear safe error and leave RecallX usable.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 6. Screenshot Intelligence

**Setup:** Add 4–6 disposable screenshots containing unique synthetic labels, including one red and one blue screenshot. OCR/color search can be tested without CLIP; CLIP requires a separate explicit download consent and approximately 606 MB of local models.

**Steps:** Search visible OCR words and a color. If CLIP is installed, build the image index, search using a description not present as text, compare top matches, restart and repeat. If video-frame search is available, open a matching result and use its timestamp link.

**Expected:** OCR and color filters find the correct screenshots. CLIP search, if enabled, remains local, returns plausible matches, and video navigation opens the corresponding position. Record latency and memory only when real inference is run.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 7. Personal Knowledge Graph

**Setup:** Index 8–10 synthetic notes with repeated project/person/topic names, but no personal data.

**Steps:** Open Discover → Graph, inspect a relationship, select a node, use keyboard navigation and any available export, then resize the window and reload the graph.

**Expected:** Nodes and links reflect indexed evidence, selection opens the expected source, labels remain readable, keyboard focus is visible, and resizing does not hide controls or freeze the app.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 8. Automatic Project Discovery

**Setup:** Add two clearly separated synthetic project folders with repeated names/topics and one unrelated folder.

**Steps:** Open Discover → Projects, review proposed groupings, save a project, exclude one file, restart, and verify the membership. If desired, test bookmark/email import only with a disposable export file.

**Expected:** Related files are grouped with understandable evidence; unrelated files can be excluded; saved project membership persists through restart; import preview requires confirmation before adding data.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 9. Memory Time Machine

**Setup:** Add a disposable watched folder.

**Steps:** Create a file, edit it, rename it, move it to a second watched folder, and delete it. Wait for watcher processing after each action. Restart RecallX and revisit Timeline.

**Expected:** Observed changes appear in order, moves are linked only when evidence is sufficient, no old content is presented as a backup, and timeline navigation opens the current file when it still exists.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 10. Document Version Intelligence

**Setup:** Create two exact copies and two synthetic documents with a few changed lines.

**Steps:** Run Discover → Versions, inspect exact duplicates and near matches, compare the changed pair, save a version group, restart, and check whether the group remains.

**Expected:** Exact duplicates are distinguished from similar documents, comparison highlights the correct changed lines, and version grouping does not claim to restore historical content.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 11. Digital Declutter

**Setup:** Make a disposable copy of an unimportant test file. Do not use a real or valuable file.

**Steps:** Review the sensitive-file list. Use the per-file cleanup action on only the disposable copy, confirm the prompt, open the Windows Recycle Bin, and restore the copy.

**Expected:** RecallX asks for confirmation, sends the file to the Windows Recycle Bin rather than permanently deleting it, and its search result updates. Canceling the prompt leaves the file untouched.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 12. Memory Rediscovery

**Setup:** Pin/annotate several synthetic files and leave the app open long enough for the rediscovery section to populate.

**Steps:** Review weekly picks and explanations, save one recommendation, dismiss another, pause recommendations, restart, and check the saved state and pause preference.

**Expected:** Recommendations link to actual indexed files and give a comprehensible reason. Saved/dismissed/paused states behave as displayed and persist according to the UI.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 13. Ask Your Files

**Setup:** Requires Ollama installed and running with a model already pulled locally. Model download and selection require your explicit choice. Index two synthetic documents with deliberately different facts.

**Steps:** Ask a question answerable from document A and verify citations. Ask to compare A and B. Ask something unsupported. Scope a query to a folder and a saved project. Try a synthetic prompt-injection string in one document; cancel one response; restart and inspect conversation history.

**Expected:** Answers use in-scope evidence, citations open the cited file/snippet, comparisons distinguish sources, unsupported questions say evidence is insufficient, folder/project scope is respected, embedded instructions are treated as document text, and cancellation stops generation.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 14. Additional Content Support

**Setup:** Use small synthetic legacy `.doc`, `.ppt`, and `.xls` files. Java 17+ is required; use a supported LTS runtime. Temurin 25.0.5.1+2 LTS x64 was detected successfully by RecallX, but Tika extraction on Java 25 still needs this manual test. Tika install and extraction are separate opt-in actions. Tika runs with the Windows user's filesystem/network access and is not OS-sandboxed; use trusted fixtures only.

**Steps:** Verify extraction starts disabled. Review the native confirmation before installation and a second confirmation before enabling. Search synthetic text inside each file. Disable extraction, confirm text passages are cleared, and verify filenames/metadata remain. Remove Tika and confirm removal succeeds.

**Expected:** No parsing occurs by default, consent is explicit, content is searchable only while enabled/indexed, disabling clears extracted text and semantic passages/cache while preserving originals and filenames, and removal cleans the component files.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

### 15. Dashboard and User Experience

**Setup:** Prepare one empty library and one populated synthetic library.

**Steps:** Complete or skip onboarding; inspect dashboard counts/recent items; switch dark/light themes and accents; resize to 800×650 and larger; trigger offline mode, an empty search, an invalid filter, and a local service restart. Navigate all pages with Tab/Shift+Tab and Narrator if available.

**Expected:** Empty/loading/error states are understandable, controls remain visible at small sizes, theme and accent preferences persist, keyboard focus is visible and ordered, dialogs can be closed and return focus, and service errors do not crash the app.

**Actual result:** ____________________  **Status:** Pass / Fail / Not run  **Bug ID:** ____________________

## Cross-feature acceptance

For the final Windows gate, use a standard account on a second Windows 11 x64 device. Prepare a disposable folder with two identical files, a legacy Office sample, and a short text file with a unique search phrase. Install the candidate, check About, then run the 15-feature checklist above. Include the native shortcut from another application, Narrator, smaller windows, both themes, restart, offline search, backup/restore, and Recycle Bin restore. Run the [upgrade and uninstall steps](WINDOWS_MANUAL_TEST_GUIDE.md#clean-install-upgrade-and-uninstall) with a previous installer if you have one and record its version. Tests that require optional components should use already installed weights or be recorded as pending until the download is approved.

- [ ] Offline operation: disconnect the network after setup. Confirm file indexing, keyword search, previews, and restart work. Optional models must already be present; no automatic download should occur.
- [ ] Restart persistence: close and reopen RecallX after indexing, saved projects, preferences, and history changes.
- [ ] Error recovery: try one corrupt/locked copy and one temporarily inaccessible folder; verify the app shows an error and remains usable.
- [ ] Accessibility: keyboard-only through every page/dialog; screen-reader labels and announcements; visible focus; zoom/text scaling; reduced motion; contrast in both themes.
- [ ] Data cleanup: remove only the disposable test folder from Privacy Center, confirm its synthetic indexed text is gone, then remove the fixture directory and restore any Recycle Bin test file.

## Supported platform and optional components

- **Private alpha target:** Windows 11 x64, standard user account. Only Windows 11 x64 has passed the installer lifecycle check on the development host. Windows 10, Windows ARM64, and clean-machine compatibility still need direct testing.
- **Runtime:** packaged RecallX includes Electron and its local API; users should not need Node.js or Python installed.
- **CLIP:** optional, on-device image/video retrieval; about 606 MB model download, CPU capable but slower on large libraries.
- **Whisper:** optional, on-device transcription; roughly 78 MB model. Requires the transcription-enabled package/runtime. Playback/transcript alignment has not received real-model alpha acceptance.
- **Ollama:** optional separate local installation and a compatible model already pulled or explicitly downloaded after consent. Local answer quality, RAM use, and latency vary by model.
- **Apache Tika:** optional legacy Office parser, Java 17+ required; currently disabled by default. Tika has not been OS-isolated. Use only trusted files; alpha testing with it is optional and should be limited to synthetic fixtures.

## Privacy explanation

RecallX indexes only folders you add. The index and optional local model files stay under the current Windows account's app-data directory. No mandatory telemetry or cloud AI is part of this alpha flow. The local API binds to loopback and uses a random per-run token; this does not protect data from other malware running as the same Windows user. Optional model downloads require consent and are stored locally. Ollama is a separate local service. Tika executes Java with the user's filesystem/network rights and is not sandboxed. Avoid real confidential data and never attach documents, extracted text, API tokens, or private paths to feedback.

## Known limitations

- The search evaluation is a 30-document synthetic set with human-authored labels and only 28 queries. It is useful as a regression signal, not a claim of real-library search quality. Semantic/hybrid and CLIP retrieval require optional models and were not run in this environment.
- The Windows x64 installer is unsigned. SmartScreen may show an unknown publisher warning; testers must verify the checksum and must not disable security controls.
- Only Windows 11 x64 installer lifecycle was verified. Old-version upgrade, target-laptop feature workflows, screen-reader/accessibility checks, and clean-machine compatibility remain pending.
- Local model inference, latency, resource use, timestamp alignment, Ask Your Files grounding and cancellation have not been fully accepted with real models.
- Tika is disabled by default but unsandboxed when enabled. Public release should continue to be considered blocked until its trust policy and isolation risk are reviewed.
- The candidate's npm production audit returned zero findings. The full npm audit reported seven moderate and one high build-tool findings, and Python audits flagged Pillow. See the [release readiness report](RELEASE_READINESS.md) for scope and release impact.

## Troubleshooting

- **Window opens but service is not ready:** wait one minute, close/reopen RecallX, then inspect `%LOCALAPPDATA%\RecallX\logs\main.log` and `api.log`. Never send `local-api.token`; redact user names and paths.
- **Folder scan stalls:** check the folder is online and readable, free disk space, ignore rules, and pending/failed queue counts in Indexing status. Reopen the app after restoring access.
- **No search result:** confirm the scan completed, try a unique exact phrase, clear filters, and check the selected folder scope. Keyword search does not understand every paraphrase without a local semantic model.
- **Semantic/image/transcription button unavailable:** check Privacy Center model status and optional package requirements. Do not assume a download started unless RecallX displayed and you accepted its consent prompt.
- **Ollama answer unavailable:** start Ollama, verify the chosen model is already installed, and retry with a synthetic question. Never paste private documents into a cloud model for troubleshooting.
- **Installer warning/checksum mismatch:** do not install. Verify the file came from the project owner and compare against the checksum file from that exact build.
- **Crash or database error:** preserve the error text and time, restart once, then export privacy-safe diagnostics. Do not attach the database or local files.

## User feedback template

```text
Feature / screen:
What I expected:
What happened:
Impact (blocks test / workaround / cosmetic):
How often:
Windows build / RecallX product version:
Steps I tried:
What worked after restart:
Would I use this feature? Why:
```

## Bug report template

```text
Title:
RecallX product version:
Windows edition / build / architecture:
Optional local components already installed (model names only):
Preconditions using synthetic fixtures:
Steps to reproduce:
Expected result:
Actual result:
Frequency:
Error message (remove private paths):
Does restart change the result?
Privacy-safe diagnostics attached? (yes/no)
```

Do not include source files, database backups, screenshots of private information, transcripts, API token files, email addresses, or full home-directory paths. Send reports privately to the project owner; do not post security-sensitive details publicly.
