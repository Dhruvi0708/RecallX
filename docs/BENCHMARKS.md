# Local search benchmark

Synthetic, text-only SQLite/FTS library benchmark. It excludes OCR and semantic-model inference. Run from the repository root with `backend/.venv/Scripts/python.exe backend/benchmark_library.py --counts 10000 100000 --output docs/benchmarks/current.json` on Windows, or `backend/.venv/bin/python backend/benchmark_library.py --counts 10000 100000` on macOS/Linux.

The committed sample at [`benchmarks/2026-12-03-local.json`](benchmarks/2026-12-03-local.json) was collected on Windows 11 with Python 3.13.9 and 12 reported logical CPUs. It measured the initial FTS search at about 0.073 seconds for 10,000 indexed synthetic files and 0.86 seconds for 100,000. Staging and commit are reported separately. These numbers describe one development machine and are not service-level guarantees.

`peak_python_traced_bytes` measures Python allocations only. It excludes SQLite's native allocations, filesystem cache, OCR/model memory, and total process RSS. Run on target hardware and measure process RSS before making memory claims.
