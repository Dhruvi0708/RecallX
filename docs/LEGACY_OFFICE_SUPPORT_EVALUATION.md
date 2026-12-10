# Legacy Office content extraction evaluation

Historical evaluation from 2026-12-08. **Superseded on 2026-12-10:** with explicit user authorization, optional Apache Tika 4.3.0 support was added for legacy `.doc`, `.ppt`, and `.xls` files. Real upstream fixtures were extracted successfully in a local smoke run. See [`TIKA_OPTIONAL_COMPONENT.md`](TIKA_OPTIONAL_COMPONENT.md) for the current installation and security design, test evidence, and Windows verification steps. Milestone 2 remains incomplete pending target-Windows and broader adversarial fixture validation.

## Options reviewed

- **Apache Tika / Apache POI:** Apache Tika documents support for old binary Microsoft Office formats. Tika's current distribution is a multi-file package with a `lib` directory, and current Tika requires Java 17 or newer. This creates a Java runtime and substantial additional packaging footprint for an otherwise Python/Electron desktop app. The exact packaged size, dependency CVE process, Windows installer behavior, and process sandboxing have not been evaluated. Tika/POI are Apache-2.0 licensed. Sources: [Tika supported formats](https://tika.apache.org/3.2.3/formats.html), [Tika downloads](https://tika.apache.org/download.html).
- **Antiword:** extracts legacy `.doc` text, but does not address `.ppt` or `.xls`. The evaluated CRAN package documents GPL-2 licensing and Windows binaries distributed through R package archives; adding a binary distribution and GPL obligations requires packaging/legal review. It is not an all-three-format solution. Source: [Antiword package metadata](https://cran.rstudio.org/web/packages/antiword/index.html).
- **olefile:** parses OLE2 compound-file structure but is not itself a document text extractor. It would require format-specific parsing for Word, PowerPoint, and Excel and additional security testing. Source: [olefile documentation](https://olefile.readthedocs.io/en/stable/).

## Decision and remaining acceptance work

The original implementation gate is partially met: the optional package is checksum-verified, Apache-2.0 licensed, installed only after explicit consent, excludes the plugins directory, runs as a bounded local subprocess, and does not bundle Java. Automated tests cover download validation, archive safety and subprocess bounds. OS-enforced network denial, a packaged Windows run, and broad malformed/adversarial document testing remain open. Treat Tika parsing as implemented but not release-verified.
