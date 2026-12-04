# RecallX roadmap: features 16–22

Status reflects the current codebase. Platform-specific release work is marked separately because it cannot be completed or signed from a single Windows development machine.

## 16. Privacy Control Center — substantially implemented

**Implemented:** paged local inventory; `.recallxignore`; confirmed per-file, per-folder, and full-index deletion; saved-search/activity history controls and retention; verified SQLite backup/restore; semantic and Ollama model controls; offline mode; balanced/quiet processing preferences; diagnostics export containing aggregate health data without paths, filenames, queries, or document contents; local search-plugin install/remove controls with strict manifest validation and explicit consent.

**Remaining:** separately encrypted database and OS-backed key management; consent UI for any future external data sources. The app currently has no document-cloud integration or telemetry.

## 17. Performance and system optimization — substantially implemented

**Implemented:** indexed SQLite filters; bounded search, preview, OCR, archive, and semantic batches; background file watcher; CPU-thread and OCR-resolution controls; content-hash extraction cache for unchanged files; cache pruning; reproducible synthetic 10k/100k library benchmark with platform, latency, and Python traced-allocation output; reduced packaged ONNX Runtime collection.

**Remaining:** optional GPU inference; virtualized large-result rendering; full process RSS and cold-start measurements across representative hardware. The benchmark's traced Python allocations are not total process memory.

## 18. Security and reliability — implemented foundations

**Implemented:** Electron context isolation, sandbox, Node integration disabled, validated IPC, navigation controls and CSP; authenticated loopback API; resolved path containment; bounded archive parsing; prompt-source and citation checks; versioned SQLite migrations; watcher reconciliation; integrity-checked backups; dependency audit workflows; supported-file open allowlist; privacy-safe diagnostic export; tests for cache, offline controls, plugins, and recovery paths.

**Remaining:** broad malicious-document corpus, dedicated fault-injection and crash-recovery suite, and repeatable automated installer/upgrade testing on clean machines.

## 19. Plugin and developer ecosystem — safe local-search plugins implemented

**Implemented:** installable JSON search manifests, strict schema/permission validation, local-only read-only search actions, native consent and removal confirmations, example manifest, and Privacy Center management. RecallX does not execute third-party code.

**Remaining:** parser/model adapter SDK and executable plugins. These require a cross-platform sandbox before supporting code execution.

## 20. Cross-platform support — packages/workflows prepared

**Implemented:** native packaging configuration and hosted build matrices for Windows x64/ARM64, Linux x64 (AppImage/DEB), and macOS Intel/Apple Silicon (DMG/ZIP); package smoke-check script; SHA-256 generation; tag-triggered release workflow; Windows installer can be built unsigned.

**Remaining:** confirm successful hosted builds and validate clean installs/upgrades on each OS; code-signing and Apple notarization certificates; signed auto-updates; published versioned releases. The current local Windows smoke test cannot run in this environment because Electron itself exits with Windows `0x80000003`, including for the standalone runtime.

## 21. Automated testing and quality assurance — core checks implemented

**Implemented:** backend tests for scanning, extraction, semantic search, privacy/storage, plugins, diagnostics, and cache behavior; Electron file-opening policy tests; cross-platform CI build/test and dependency audits; package smoke-check workflow step; local 10k/100k benchmark.

**Remaining:** successful hosted CI/release runs, Electron UI end-to-end and watcher suites, systematic OCR/citation quality evaluation, memory-leak and installer/upgrade regression runs.

## 22. Open-source launch and documentation — launch materials prepared

**Implemented:** AGPLv3 license, README, architecture, contribution guide, code of conduct, security policy, changelog, roadmap, plugin documentation and sample, brand notes, existing GitHub Pages landing page, a separate responsive multi-page Vercel-ready site with simulated demo, release-aware downloads, dynamic sitemap and robots endpoints, deployment/release guides, third-party license inventory generator and bundled license texts, GitHub Pages workflow, desktop release workflow and checksum generation.

**Remaining:** verified product screenshots, Vercel project/domain setup and deployment verification, successful hosted Pages deployment and versioned release publication, community issue labeling and launch. Signing needs repository signing secrets and a version tag matching `package.json`; those credentials are not present in this workspace.
