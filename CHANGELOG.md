# Changelog

## Unreleased

### Windows 0.1.0 private beta candidate

- Fixed a Versions view crash while discovery data is loading. Late responses now stay associated with the requested tab.
- Fixed the empty dashboard shortcut to the timeline and improved Preferences keyboard focus and Escape behavior.
- Added packaged checks for onboarding, About version display, focus restoration, and Versions navigation.
- Refreshed the [search evaluation](docs/BENCHMARKS.md), [test guide](docs/PRIVATE_BETA_GUIDE.md), and [release gates](docs/RELEASE_READINESS.md). Optional AI and Tika remain subject to separate verification.

- Added Quick Recall, an always-on-top search window opened with `Ctrl+Shift+Space`, plus keyboard navigation, file open/reveal, path and text copy, local recents, and a system tray menu.
- Added automatic incremental indexing for selected folders, including create, modify, delete, rename, and move events. A debounced SQLite queue survives restarts, retries failed events up to five times, and exposes local watcher health.
- Added a knowledge timeline for browsing indexed files by last-modified date, with time range, folder, and file type filters.
- Added locally persisted smart collections that save a search phrase and its folder, category, and sort filters.
- Added a SQLite migration for saved collections and local API routes for timeline and collection management.
- Added local perceptual image hashes during scanning and a “Find similar” action in screenshot previews.
- Added a random per-session token between Electron and the loopback API; the API rejects unauthenticated requests and cleans up its token at shutdown.
- Updated semantic retrieval to score embedding rows in bounded NumPy batches instead of loading the full vector index into memory at once.
- Added a Windows x64 NSIS installer configuration and a PyInstaller-bundled local API, so installed users do not need a separate Python runtime.
- Added RecallX branding to the Windows application and installer icons, plus an installer build command and setup notes.
- Added native Linux AppImage/Debian and macOS DMG/ZIP package targets, OS-native data directories, and a platform-matched bundled API launcher.
