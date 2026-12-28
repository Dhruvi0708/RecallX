# Desktop release guide

The repository has native packaging workflows for Windows x64/ARM64, Linux x64, and macOS Intel/Apple Silicon. Hosted workflows build on native runners, run backend plus Electron/renderer checks, package the app and API, smoke-check installers where supported, and retain checksum-bearing candidate files as workflow artifacts. They do not create or publish a GitHub Release; review and publish artifacts manually only after the release gates below pass.

## Prepare a release

1. Confirm the approved product version in `package.json` and document user-visible changes in `CHANGELOG.md`.
2. Review the diff and run the local build and backend tests.
3. Run the release-candidate workflow with a tag exactly matching the package version, such as `v0.1.0` (or push that tag only when its Actions run should build candidates). The workflow uploads candidates to Actions artifacts and does not publish them.
4. Review every platform artifact and checksum from the Actions run before manually creating any public release.

If you later create a GitHub Release manually, mark `v0.*` and alpha/beta/rc versions as prereleases. Do not create a stable release until the native builds, installers, clean-install experience and every blocking item in `docs/RELEASE_READINESS.md` have been reviewed.

## Signing status

Without signing secrets, Windows installers are unsigned and macOS builds are not notarized. Users may see operating-system warnings. Add the corresponding GitHub Actions secrets (`CSC_LINK`, `CSC_KEY_PASSWORD`, and Apple notarization credentials) only after acquiring and securely storing valid certificates. Confirm the build logs and artifact signatures before claiming signed distribution.

Automatic in-app updates are intentionally not enabled. Enable them only after signed artifacts, update metadata hosting, and a tested rollback path are in place. Never commit signing certificates, passwords, or generated release artifacts to Git.

## Local package commands

Build on the matching native OS/architecture. The commands validate the host, compile the desktop app, bundle the local API, generate a third-party license inventory, run the packaged smoke check, and write checksums:

- Windows x64: `npm run package:win`
- Windows x64 with the optional faster-whisper runtime: `npm run package:win:transcription`
- Windows ARM64: `npm run package:win-arm64`
- Linux x64: `npm run package:linux`
- macOS native architecture: `npm run package:mac`

Artifacts are written under `release/` and are ignored by Git.

## GitHub handoff

Suggested description: Local-first Windows desktop search with incremental indexing, Quick Recall, document previews, and optional on-device AI.

Suggested topics: `desktop-search`, `local-first`, `electron`, `react`, `fastapi`, `sqlite-fts5`, `windows`, `semantic-search`.

With maintainer approval, push the reviewed candidate with `git push origin main`. Updates under `docs/` also trigger the repository's GitHub Pages workflow. Create and push `v0.1.0` only after a GO decision and explicit release authorization. Have the installer, checksum manifest, license inventory and changelog ready before creating the release. After publishing, verify that the displayed version matches About and that a fresh download hashes to the published SHA-256. Update the README with the verified installer link.
