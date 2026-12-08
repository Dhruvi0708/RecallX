# Local search benchmark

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
