# Local search benchmark

## Windows 0.1.0 candidate relevance run

Run `backend/.venv/Scripts/python.exe scripts/evaluate-search-quality.py --output docs/benchmarks/alpha-search-release-candidate.json` from the root. The disposable SQLite database uses 30 synthetic records and 28 author-labeled queries, with eight held out and nine timed samples per query. See the [fixture](benchmarks/alpha-search-evaluation.json) and [raw candidate run](benchmarks/alpha-search-release-candidate.json).

| Held out | P@5 | P@10 | Recall@10 | MRR | nDCG@10 | Median / p95 |
|---|---:|---:|---:|---:|---:|---:|
| Keyword baseline | .1143 | .0571 | .5000 | .5714 | .5162 | 33.4 / 47.0 ms |
| Keyword with bounded fallback | .2000 | .1000 | .8571 | 1.0000 | .8895 | 22.3 / 36.6 ms |

Precision uses fixed slots (five or ten). Relevance metrics use the seven answerable held-out queries. Both paths returned zero false positives across all three no-result queries. Model-based search was not measured. Timing is uncached and machine-specific. Use the earlier larger SQLite and filesystem workloads below for scale context.

To evaluate with an existing BGE model cache, supply `--cached-semantic-model <cache-directory>` and a separate `--output` path. The runner copies the existing cache, sets offline mode, runs the production index job and calls the semantic and hybrid handlers. Both routes require query text, so they exclude filter-only cases. On the same eight held-out queries, both reached P@5 .2571, P@10 .1286, recall@10 1.0000, MRR 1.0000 and nDCG@10 .9885. Both returned results for the one held-out query without a relevant file. Median/p95 was 47.2/81.3 ms for semantic and 48.6/75.9 ms for hybrid. The model indexed 30 passages in 3.923 s with 261.4 MiB sampled peak process RSS across indexing and retrieval. See the [offline model run](benchmarks/semantic-search-release-candidate.json).

The [candidate scale run](benchmarks/library-release-candidate.json) used `backend/.venv/Scripts/python.exe backend/benchmark_library.py --counts 1000 10000 100000 --scan-counts 1000 --output docs/benchmarks/library-release-candidate.json` with packaging and tests running concurrently. The 100,000-row index returned 100 results in 1,065.8 ms uncached and 34.5 ms cached, with 62.4 MiB peak process RSS. The 1,000-file scan took 47.9 s at 20.9 files/s. The unchanged rescan took 9.4 s with zero extraction calls. Compare runs on an idle machine before attributing timing differences to a code change.

The [Ollama candidate run](benchmarks/ollama-release-candidate.json) used the production streaming endpoint with an installed `qwen2.5:1.5b-instruct` model and fictional files. To reproduce the user-visible checks, index two plain-text files named `northstar-launch-plan.md` and `northstar-release-notes.md`. Include “Launch checkpoint: Friday” in the plan and mention Northstar onboarding in both. Save the two files into a project, and create an empty project in a separate isolated test profile if verifying API scoping. In Search, ask the folder-scoped question “What is the launch checkpoint in the Northstar Launch Plan? Cite the document.” Then select the saved project and ask “Northstar onboarding.” Check that citations open the intended source and that an empty project never broadens to the full library. For model availability and an inference smoke without app fixtures, run `powershell.exe -NoProfile -File scripts/windows-release-check.ps1 -Task models -OllamaModel 'qwen2.5:1.5b-instruct'`.

Synthetic, text-only SQLite/FTS library benchmark. It excludes OCR and semantic-model inference. Run from the repository root with `backend/.venv/Scripts/python.exe backend/benchmark_library.py --counts 10000 100000 --output docs/benchmarks/current.json` on Windows, or `backend/.venv/bin/python backend/benchmark_library.py --counts 10000 100000` on macOS/Linux.

The committed sample at [`benchmarks/2026-12-03-local.json`](benchmarks/2026-12-03-local.json) was collected on Windows 11 with Python 3.13.9 and 12 reported logical CPUs. It measured the initial FTS search at about 0.073 seconds for 10,000 indexed synthetic files and 0.86 seconds for 100,000. Staging and commit are reported separately. These numbers describe one development machine and are not service-level guarantees.

`peak_python_traced_bytes` measures Python allocations only. It excludes SQLite's native allocations, filesystem cache, OCR/model memory, and total process RSS. Run on target hardware and measure process RSS before making memory claims.

## Milestone 1 measurements — 2026-12-08

Current Windows 11 10.0.26200-SP0 x64, AMD64, Python 3.13.9, SQLite 3.51.0, 12 logical CPUs. Full machine RAM and CPU model were not available in the benchmark report. Results are from disposable synthetic data, not a user's personal files. See [`milestone1-2026-12-08.json`](benchmarks/milestone1-2026-12-08.json) and [`milestone1-rescan-2026-12-08.json`](benchmarks/milestone1-rescan-2026-12-08.json) for raw measurements.

| Dataset | Initial indexing / staging | Commit | First search | Cached search | Incremental peak RSS |
|---:|---:|---:|---:|---:|---:|
| 1,000 synthetic SQLite records | 0.071 s | 0.038 s | 28.9 ms | 2.23 ms | 2.91 MiB |
| 10,000 synthetic SQLite records | 0.627 s | 0.309 s | 50.7 ms | 3.97 ms | 8.15 MiB |
| 50,000 synthetic SQLite records | 3.063 s | 1.666 s | 63.9 ms | 3.98 ms | 9.28 MiB |
| 100,000 synthetic SQLite records | 6.453 s | 3.743 s | 93.9 ms | 7.01 ms | 12.03 MiB |
| 1,000 real filesystem `.txt` files | 3.997 s (250.2 files/s) | 0.034 s | 25.5 ms | — | 4.94 MiB |
| 10,000 real filesystem `.txt` files | 74.888 s (133.5 files/s) | 0.325 s | 52.0 ms | — | 36.11 MiB |

Real filesystem scan includes traversal, SHA-256 hashing for small files, text extraction, batching/staging, and reports commit separately. The no-change rescan measured 1.443 s for 1,000 files (692.8 files/s) and 14.787 s for 10,000 files (676.3 files/s); both had **zero extraction calls**. The unchanged rescan still reads small files to verify hashes and performs DB staging/commit. This was a synthetic test tree on the local Windows filesystem, not SMB or removable storage.

The benchmark's `recall_at_100` is intentionally a top-100 cap: for 10,000 records there are 435 ground-truth query matches, so returning 100 gives at most 23.0%; for 100,000 there are 4,348, so the maximum is 2.3%. It is not a relevance score and does not show ranking quality. Search latency and returned counts are raw measurements only. A separate relevance judgment set and target-library evaluation are still needed before making quality claims.
