# Optional Tika process security review

Reviewed 2026-12-10 for the RecallX optional Apache Tika 4.3.0 parser.

## Current safeguards and remaining exposure

RecallX requires explicit installation consent, pins the official archive size and SHA-512, checks ZIP entry paths and expansion bounds, excludes the optional plugins directory, accepts only local `.doc`, `.ppt`, and `.xls` paths, starts no Tika server, caps parser input/output/elapsed time/heap, uses a Windows Job Object for process memory and CPU time, and kills the parser on cancellation. The original document is only read by this code path. Unit tests cover archive rejection, mocked corrupt/non-zero parser results, oversized inputs/output, timeout and cancellation; these are not substitutes for hostile real-parser fixtures.

The parser currently runs as a child process under the same Windows user token as the RecallX backend. Therefore it can inherit that user's filesystem access and network access. Passing a local path and omitting a Tika server are useful reductions in exposure, **not OS-enforced network or filesystem isolation**. The app currently uses the system temporary directory for parser output; cleanup is guaranteed by `TemporaryDirectory`, but the Java process can access other resources available to its user token. Malicious documents could exploit a parser/dependency bug within those limits.

## Windows isolation investigation

Windows AppContainer is the most practical OS boundary to investigate: Microsoft documents network isolation, granular capabilities, and file access restricted to explicitly granted resources. It does not require changing Windows Firewall rules. A safe RecallX design would need a small, purpose-built native launcher using supported Win32 process-creation security capabilities, with no Internet/Intranet/server capabilities; a per-invocation directory containing a read-only copy of the input and required parser libraries; narrowly granted read/write ACLs for that AppContainer SID; and the existing job/time/output controls around the process. The broker would copy the source before parse, hash/size-check it, and delete the private working directory after process exit.

This launcher is **not implemented**. Python `subprocess.Popen` does not provide the necessary AppContainer security-capability setup in the current code. Implementing it safely requires a new native Windows build artifact, packaging/signing integration, ACL and failure-path review, and tests on supported Windows versions. Do not claim that current RecallX parsing is isolated. No firewall policy was changed, and no administrator privileges were requested.

References: [Microsoft AppContainer isolation](https://learn.microsoft.com/en-us/windows/win32/secauthz/appcontainer-isolation), [launching an AppContainer](https://learn.microsoft.com/en-us/windows/win32/secauthz/implementing-an-appcontainer), [Windows Firewall rules and local administrator requirement](https://learn.microsoft.com/windows/security/operating-system-security/network-security/windows-firewall/rules).

## Parser and dependency advisory review

Apache's official [Tika security page](https://tika.apache.org/security.html) describes its CVE list as incomplete. Its listed CVE-2025-54988 applies to PDF XFA parsing in versions 1.13 through 3.2.1, below the pinned Tika 4.3.0 release. The listed older advisories have ranges that are missing or incomplete; this review does not infer that every transitive dependency or the user's Java runtime is vulnerability-free. Apache Tika 4.3.0 changes parsing defaults and limits; see its [release notes](https://tika.apache.org/4.3.0/index.html) and [security model](https://tika.apache.org/security-model.html). A full dependency/SBOM vulnerability scan and review of the locally installed Java runtime remain release gates.

## Required hostile-fixture acceptance before calling this secure

On a disposable Windows profile with no valuable files, run checksum-verified Tika against corrupt, encrypted, malformed, external-entity, embedded-resource, decompression-bomb, and oversized documents. Verify bounded memory, CPU, wall time, stdout and disk use; cancellation and child-process cleanup; no writes outside the private parser directory; no outbound network traffic; unchanged originals; graceful filename/metadata fallback; and correct cache invalidation. Repeat under the AppContainer launcher before enabling an “isolated parser” label. Until then, users should enable Tika only for documents they trust and accept the documented same-user process risk.
