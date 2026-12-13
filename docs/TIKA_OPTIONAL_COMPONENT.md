# Experimental legacy Office parser

Updated 2026-12-13. RecallX can optionally extract text from binary `.doc`, `.ppt`, and `.xls` files with Apache Tika. Keyword and filename indexing continues when Tika or Java is unavailable.

## Approved package

- Apache Tika **4.3.0**, Apache-2.0.
- Official package: `tika-app-4.3.0.zip`, **61,388,952 bytes** (58.5 MiB).
- Apache-published SHA-512: `f5a54606a384f9658c33227630e7daa40589cfc74d852749c726a8bfbbcf6bb6566f4cb77880c1697b7e0eed3f1d5fa510bb1ffc9249793282b8239513036a61`.
- The extracted launcher, 112 parser libraries, `LICENSE`, and `NOTICE` occupy **66,034,286 bytes** (63.0 MiB) in this verification build. The optional `plugins/` directory is deliberately not installed.
- Java 17 or newer must already be installed. RecallX checks `RECALLX_JAVA_HOME` first and then `PATH`; it does not download or bundle Java.
- Installed files are stored beside the local database under `optional-components/tika/4.3.0`; removing Tika does not remove original documents or indexed metadata.

The exact Apache release, SHA-512, license, size, Java requirement, and security notice were checked before implementation. Apache publishes signatures as well; this build verifies the official SHA-512 but does not validate the PGP signature. Apache notes that its reported security issues list may be incomplete, so future releases still require review. Sources: [Apache Tika downloads](https://tika.apache.org/download.html), [Tika 4.3.0 documentation](https://tika.apache.org/4.3.0/index.html), [Tika security notices](https://tika.apache.org/security.html), and [Tika security model](https://tika.apache.org/security-model.html).

## Separate install and extraction consent

- Tika is not installed at startup or during indexing. The user starts the optional installation from Privacy Center and accepts a native Electron download confirmation. **Installation does not enable extraction.** Parsing is disabled by default in the database and requires a separate native security confirmation for trusted files.
- The archive is streamed from Apache over HTTPS, pinned to the release URL, exact byte count, and SHA-512. It is extracted into a temporary directory with path/link, size, entry-count, and compression-ratio checks, then atomically installed.
- Only the local input file path is passed to the standalone CLI. RecallX does not start a Tika server or provide URLs, plugins, or a remote parsing endpoint. No macros are launched by RecallX. Network access is not disabled for the Java process at the operating-system firewall layer; Tika receives only the local document path and does not expose a network service.
- Input files are limited to 32 MiB. Extraction has a 35-second wall-clock cap, a 2 MiB stdout cap, Java heap/metaspace/direct-memory caps, and a Windows Job Object aggregate memory and CPU-time limit. Non-Windows test runs use OS resource limits where supported.
- Temporary extraction output is deleted automatically. A successfully extracted text body is cached by source SHA-256 and extension. Failed, empty, encrypted, corrupt, or oversized inputs are not cached; filenames and metadata remain indexed.
- Uninstall is refused while a legacy Office extraction is active.
- A damaged, locked, encrypted, malformed, unsupported, or resource-limited file keeps its original bytes. RecallX reports extraction as unavailable and retains filename/metadata search. Disabling the parser clears legacy Office extracted text from indexed search, semantic passages, and extraction cache while preserving names, metadata, and originals.

See [`TIKA_SECURITY_REVIEW.md`](TIKA_SECURITY_REVIEW.md) for the current process threat model and AppContainer investigation. The same-user Java process is not OS-isolated from network or filesystem access. The separate opt-in reduces default exposure but does not make Tika safe for untrusted files.

## Verification evidence

Automated tests cover the published checksum flow with mocked HTTP, checksum mismatch cleanup, unsafe ZIP names, plugin exclusion, Java-independent status paths, bounded subprocess arguments/output, sensitive declutter exclusions, and saved-project scope logic. These mocks do **not** simulate Apache's real parser.

On 2026-12-10, the actual Apache ZIP hash matched the value above. With an installed Java 23.0.1 runtime, actual Tika 4.3.0 extraction succeeded for these small Apache Tika upstream test fixtures:

- [`test.doc`](https://github.com/apache/tika/blob/main/tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-microsoft-module/src/test/resources/test-documents/test.doc) — extracted `test`.
- [`testPPT.ppt`](https://github.com/apache/tika/blob/main/tika-parsers/tika-parsers-standard/tika-parsers-standard-modules/tika-parser-microsoft-module/src/test/resources/test-documents/testPPT.ppt) — extracted slide text.
- [`testEXCEL.xls`](https://github.com/apache/tika/blob/main/tika-parsers/tika-parsers-standard/tika-parser-microsoft-module/src/test/resources/test-documents/testEXCEL.xls) — extracted sheet name and cell text.

The upstream fixtures and 58.5 MiB ZIP used for this local check were temporary and are not included in the application repository. Actual fixture extraction passed on this workstation, but packaged Windows startup and target-device Java distributions remain manual checks.

On 2026-12-13, RecallX's `legacy_office.detect_java()` was also checked with Eclipse Temurin OpenJDK **25.0.5.1+2 LTS** x64. The official JRE ZIP was SHA-256 verified (`3260a1b9899f30ac80d737daafc053042c525249f52d066101fbf81d78d73f25`), Java reported `25.0.5.1 LTS`, and RecallX returned `available: True` when `RECALLX_JAVA_HOME` pointed to that JRE. The temporary runtime was removed. This verifies runtime detection only: Tika 4.3.0 extraction on Java 25, its native-consent install flow, disable/cache cleanup, and removal were not run because no Tika component was installed and the test must use the app's explicit confirmation flow. Complete the Windows steps below before claiming Tika compatibility with Java 25.

## Windows smoke check

1. Install a supported Java 17+ runtime. If RecallX does not find it, set `RECALLX_JAVA_HOME` to the JDK/JRE directory containing `bin\java.exe`, then restart RecallX.
2. Open Privacy Center → Legacy Office search. Verify Java availability, package version, download size, license, and SHA-512 are visible.
3. Turn off Offline mode, click **Install optional parser**, inspect the native consent message, and cancel. Confirm no component files appear.
4. Repeat and accept. Wait for the verified download to finish; confirm text inside `.doc`, `.ppt`, and `.xls` fixtures becomes searchable. Cancel one in-progress download and verify temporary files are removed.
5. Try an encrypted, corrupt, locked, and larger-than-32-MiB document. Each should retain searchable filename/metadata and show a safe explanation.
6. Attempt removal while extraction is active; RecallX should refuse. Retry after extraction ends and confirm component removal leaves originals and file inventory intact.
7. Repeat with Offline mode on. The download action must remain disabled; previously installed Tika may still parse files locally.

Known limitation: this desktop build cannot force a Java child process into a per-process Windows Firewall deny rule without adding an OS-level sandbox or changing firewall policy. The subprocess does not run a Tika server, has no plugin directory, and receives only local document paths. This is not a claim of OS-enforced network isolation.
