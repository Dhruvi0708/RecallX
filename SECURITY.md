# Security policy

## Supported versions

Security fixes are developed on the latest version in the `main` branch. Download releases only from the official RecallX GitHub repository.

## Reporting a vulnerability

Please do not publish exploit details in a public issue. Use GitHub's private vulnerability reporting for this repository when it is enabled. Otherwise contact the repository owner through GitHub and include steps to reproduce, affected versions, and impact. Do not include real personal documents or extracted file content in reports.

## Security notes

RecallX binds its local API to loopback and requires a random per-session token. The token is not a boundary against malware running as the same Windows user. The index follows the current OS account's file permissions and is not separately encrypted. Semantic and other optional model downloads need a network connection the first time; document contents are processed locally. Optional Apache Tika is disabled by default, requires a separate native confirmation before parsing, and clears its extracted text when disabled. It has not been placed in an OS sandbox and should only parse trusted legacy Office files. See [release readiness](docs/RELEASE_READINESS.md) and [Tika security review](docs/TIKA_SECURITY_REVIEW.md) for trust boundaries and open checks.
