# Security policy

## Supported versions

Security fixes are developed on the latest version in the `main` branch. Download releases only from the official RecallX GitHub repository.

## Reporting a vulnerability

Please do not publish exploit details in a public issue. Use GitHub's private vulnerability reporting for this repository when it is enabled. Otherwise contact the repository owner through GitHub and include steps to reproduce, affected versions, and impact. Do not include real personal documents or extracted file content in reports.

## Security notes

RecallX binds its local API to loopback and requires a per-session token. The index follows the current OS account's file permissions and is not separately encrypted. Semantic model downloads require a network connection the first time; document contents are processed locally. See [README.md](README.md#privacy-and-data) for current limitations.
