# Legacy Office content extraction evaluation

Evaluated 2026-12-08 for RecallX Milestone 2. The app recognizes legacy `.doc`, `.ppt`, and `.xls` extensions, but its current extractor does not read their document text. Do not describe these formats as searchable by content until a real parser is implemented and verified.

## Options reviewed

- **Apache Tika / Apache POI:** Apache Tika documents support for old binary Microsoft Office formats. Tika's current distribution is a multi-file package with a `lib` directory, and current Tika requires Java 17 or newer. This creates a Java runtime and substantial additional packaging footprint for an otherwise Python/Electron desktop app. The exact packaged size, dependency CVE process, Windows installer behavior, and process sandboxing have not been evaluated. Tika/POI are Apache-2.0 licensed. Sources: [Tika supported formats](https://tika.apache.org/3.2.3/formats.html), [Tika downloads](https://tika.apache.org/download.html).
- **Antiword:** extracts legacy `.doc` text, but does not address `.ppt` or `.xls`. The evaluated CRAN package documents GPL-2 licensing and Windows binaries distributed through R package archives; adding a binary distribution and GPL obligations requires packaging/legal review. It is not an all-three-format solution. Source: [Antiword package metadata](https://cran.rstudio.org/web/packages/antiword/index.html).
- **olefile:** parses OLE2 compound-file structure but is not itself a document text extractor. It would require format-specific parsing for Word, PowerPoint, and Excel and additional security testing. Source: [olefile documentation](https://olefile.readthedocs.io/en/stable/).

## Decision and remaining acceptance work

No dependency was added. Before implementation, measure a reproducible Windows package for a proposed parser, confirm license compatibility and transitive dependencies, document vulnerability updates, test malformed and adversarial files, enforce CPU/memory/time limits, and verify no macro or embedded active content executes. Then add separately tested DOC/PPT/XLS extraction with source references and explicit unsupported/corrupt-file behavior. Current Milestone 2 status remains **incomplete** for legacy Office extraction.
