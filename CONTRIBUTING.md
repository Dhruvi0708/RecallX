# Contributing to RecallX

Thanks for helping improve RecallX. Keep changes focused, explain privacy or indexing effects, and avoid adding network access to file-processing paths.

## Development setup

1. Install Node.js 22 or later and Python 3.13.
2. Run `npm ci` in the repository root.
3. Create and activate a Python virtual environment in `backend`, then install `backend/requirements.txt`.
4. Run `npm run electron:dev` to start the desktop app and its loopback-only API.

## Before opening a pull request

```powershell
npm run build
cd backend
python -m pytest -q
```

For changes to the native application, build on the target operating system with its matching `npm run package:<platform>` script. Do not commit generated release artifacts, downloaded model weights, local databases, or credentials.

## Pull requests

- Describe the user-visible change and how you verified it.
- Add or update focused tests for parser, storage, API, or security behavior.
- Update the README, changelog, or architecture notes when behavior changes.
- Preserve local-first behavior and keep originals untouched unless the user explicitly confirms an OS trash action.
- Include screenshots for visible UI changes when available.
