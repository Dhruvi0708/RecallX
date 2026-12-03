"""Reproducible synthetic RecallX keyword-search benchmark.

Run `python backend/benchmark_library.py --counts 10000 100000` from the repository root.
All generated database data is temporary and isolated from the user's library.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import tempfile
import time
import tracemalloc
import uuid
from pathlib import Path


def benchmark(count: int) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="recallx-benchmark-") as temporary:
        os.environ["RECALLX_DATABASE_PATH"] = str(Path(temporary) / "benchmark.sqlite3")
        from recallx_api.storage import begin_scan, finish_scan, search_files, stage_files

        folder = Path(temporary) / "synthetic-library"
        folder.mkdir()
        scan_id = uuid.uuid4().hex
        folder_id, _ = begin_scan(scan_id, folder)
        tracemalloc.start()
        start = time.perf_counter()
        for offset in range(0, count, 500):
            batch = []
            for index in range(offset, min(offset + 500, count)):
                batch.append({
                    "relative_path": f"projects/project-{index:06}.md", "name": f"project-{index:06}.md",
                    "extension": "MD", "category": "Code", "size_bytes": 180,
                    "modified_at": "2026-01-01T00:00:00+00:00",
                    "text_content": f"RecallX benchmarkneedle project record {index} planning and research.",
                })
            stage_files(scan_id, folder_id, batch)
        indexed_at = time.perf_counter()
        finish_scan(scan_id, folder_id, {
            "files_seen": count, "supported_count": count, "unsupported_count": 0,
            "total_bytes": count * 180, "errors_count": 0, "file_types": {"Code": count},
        })
        first_search = time.perf_counter()
        results = search_files("benchmarkneedle")
        searched_at = time.perf_counter()
        _, peak_memory = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        return {
            "files": count,
            "staging_seconds": round(indexed_at - start, 3),
            "commit_seconds": round(first_search - indexed_at, 3),
            "first_search_seconds": round(searched_at - first_search, 4),
            "results_returned": len(results),
            "peak_python_traced_bytes": peak_memory,
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--counts", nargs="+", type=int, default=[10_000])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if any(value < 1 or value > 100_000 for value in args.counts):
        parser.error("Counts must be between 1 and 100000.")
    report = {
        "benchmark": "RecallX synthetic SQLite keyword search",
        "environment": {"platform": platform.platform(), "python": platform.python_version(), "cpu_count": os.cpu_count()},
        "memory_note": "peak_python_traced_bytes excludes native SQLite and model allocations; it is not process RSS.",
        "runs": [benchmark(count) for count in args.counts],
    }
    output = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
