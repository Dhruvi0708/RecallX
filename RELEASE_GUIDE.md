# Desktop release guide

The repository has native packaging workflows for Windows x64/ARM64, Linux x64, and macOS Intel/Apple Silicon. Hosted workflows build on native runners; they run backend and Electron file-policy checks, package the app and API, smoke-check installers where supported, and attach SHA-256 checksums. A tag release is created only after every matrix build passes.

## Prepare a release

1. Update `version` in `package.json` and document user-visible changes in `CHANGELOG.md`.
2. Review the diff and run the local build and backend tests.
3. Push a tag exactly matching the package version, such as `v0.1.0`. The release workflow also supports manual dispatch with an existing matching tag.
4. Review every platform artifact and `SHA256SUMS.txt` on the GitHub Release page before sharing it.

`v0.*` and alpha/beta/rc tags are marked prerelease. Tags for later versions are marked stable. Do not create a stable release until the native builds, installers, and clean-install experience have been reviewed.

## Signing status

Without signing secrets, Windows installers are unsigned and macOS builds are not notarized. Users may see operating-system warnings. Add the corresponding GitHub Actions secrets (`CSC_LINK`, `CSC_KEY_PASSWORD`, and Apple notarization credentials) only after acquiring and securely storing valid certificates. Confirm the build logs and artifact signatures before claiming signed distribution.

Automatic in-app updates are intentionally not enabled. Enable them only after signed artifacts, update metadata hosting, and a tested rollback path are in place. Never commit signing certificates, passwords, or generated release artifacts to Git.

## Local package commands

Build on the matching native OS/architecture. The commands validate the host, compile the desktop app, bundle the local API, generate a third-party license inventory, run the packaged smoke check, and write checksums:

- Windows x64: `npm run package:win`
- Windows ARM64: `npm run package:win-arm64`
- Linux x64: `npm run package:linux`
- macOS native architecture: `npm run package:mac`

Artifacts are written under `release/` and are ignored by Git.
