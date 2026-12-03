# RecallX roadmap: features 16–22

Status reflects the current repository. “Partial” means a foundation exists but some roadmap bullets remain.

## 16. Privacy Control Center — partial

**Implemented:** exact paged local file inventory and selected folder paths; `.recallxignore` exclusions; confirmed per-file/per-folder index removal; search/activity/Ask-history clearing; confirmed full index reset; activity tracking and retention controls; SQLite backup and restore with integrity validation; documented storage and privacy limits; no telemetry by default.

**Still needed:** separately encrypted index and key management; in-app download/removal controls for semantic and Ollama model weights; a global offline switch; explicit-consent UI for future external data sources.

## 17. Performance and system optimization — partial

**Implemented:** SQLite indexes for folder/date, category/size, and activity queries; bounded search, preview, OCR, archive, and semantic batches; background watcher worker; capped embedding CPU threads; metadata fingerprints for duplicate reporting.

**Still needed:** OCR caching; configurable CPU/battery mode; optional GPU support; virtualized result rendering; reproducible 10k/100k-file benchmarks, startup/search latency and memory measurements; package-size reduction.

## 18. Security and reliability — partial

**Implemented:** Electron context isolation, sandbox, Node integration disabled, narrow validated IPC, strict navigation checks and CSP; authenticated loopback API; resolved path containment; bounded archive parsing; untrusted prompt passages and citation validation; SQLite migrations; startup watcher reconciliation; verified backups and restore; dependency lockfiles.

**Still needed:** automated dependency vulnerability scanning, comprehensive file-opening allowlist policy, privacy-safe diagnostic log export, corruption/crash recovery fault injection, and a wider malicious-document corpus.

## 19. Plugin and developer ecosystem — design documented

**Implemented:** a proposed manifest, extension points, least-privilege permissions, process-isolation requirements, and contribution boundary in [`plugins/README.md`](plugins/README.md).

**Still needed:** executable plugin host, sandbox, permissions UI, install/remove flow, SDK, parser/search/model integrations, and working example plugins. RecallX does not execute third-party plugin code.

## 20. Cross-platform support — partial

**Implemented:** native package scripts for Windows x64, Linux x64 (AppImage/DEB), and the current macOS host architecture (DMG/ZIP); cross-platform CI checks and manual native package workflows.

**Still needed:** clean-machine install/uninstall verification, Windows ARM64, macOS Intel and Apple Silicon matrix, Linux watcher/shortcut checks, code signing/notarization, signed auto-updates, and publishing versioned GitHub releases. The local Windows package and SHA-256 checksum are generated; the installer is unsigned.

## 21. Automated testing and quality assurance — partial

**Implemented:** unit coverage for scanning, parsers/OCR paths, semantic search, privacy storage, backup/restore, archive safety, plus GitHub Actions build and test checks.

**Still needed:** Electron end-to-end and watcher suites, systematic citation/OCR evaluation, large-library and memory-leak tests, crash recovery, offline behavior, and installer/upgrade regression runs.

## 22. Open-source launch and documentation — partial

**Implemented:** AGPLv3 license, README, architecture, contribution guide, code of conduct, security policy, issue/PR templates, changelog, roadmap, plugin design notes, brand palette, static landing page with latest Windows download link, direct dependency/model notices.

**Still needed:** verified app screenshots, animated demos and product video; configure and test GitHub Pages; publish signed/versioned GitHub releases with checksums; third-party notices and model-license inventory; good-first-issue labeling and community launch.
