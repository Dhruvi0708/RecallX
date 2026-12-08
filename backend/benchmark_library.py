"""Reproducible synthetic RecallX keyword-search benchmark.

Run `python backend/benchmark_library.py --counts 10000 100000` from the repository root.
All generated database data is temporary and isolated from the user's library.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import os
import platform
import sqlite3
import threading
import tempfile
import time
import tracemalloc
import uuid
from pathlib import Path

TOPICS = (
    "renewal forecast capacity planning", "customer invoice reconciliation", "product launch research",
    "team meeting decisions", "security review action items", "quarterly roadmap staffing",
    "supplier contract terms", "design feedback prototype", "travel expense receipt", "training notes",
    "support escalation analysis", "database migration checklist", "marketing campaign performance",
    "budget variance and hiring", "release schedule dependencies", "customer interview themes",
)


def process_rss_bytes() -> int:
    """Return current process working set/RSS using only the Python standard library."""
    if os.name == "nt":
        class ProcessMemoryCounters(ctypes.Structure):
            _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong),
                        ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                        ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                        ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                        ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]
        counters = ProcessMemoryCounters()
        counters.cb = ctypes.sizeof(counters)
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.GetCurrentProcess.restype = ctypes.c_void_p
        psapi = ctypes.WinDLL("psapi", use_last_error=True)
        psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.POINTER(ProcessMemoryCounters), ctypes.c_ulong]
        psapi.GetProcessMemoryInfo.restype = ctypes.c_int
        process = kernel32.GetCurrentProcess()
        if psapi.GetProcessMemoryInfo(process, ctypes.byref(counters), counters.cb):
            return int(counters.WorkingSetSize)
    elif Path("/proc/self/statm").exists():
        resident_pages = int(Path("/proc/self/statm").read_text().split()[1])
        return resident_pages * int(os.sysconf("SC_PAGE_SIZE"))
    else:
        try:
            import resource
            value = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
            return value if platform.system() == "Darwin" else value * 1024
        except (ImportError, OSError, AttributeError):
            pass
    return 0


class RssSampler(threading.Thread):
    def __init__(self) -> None:
        super().__init__(name="RecallX benchmark RSS sampler", daemon=True)
        self.stopping = threading.Event()
        self.peak_bytes = process_rss_bytes()

    def run(self) -> None:
        while not self.stopping.wait(0.02):
            self.peak_bytes = max(self.peak_bytes, process_rss_bytes())

    def stop(self) -> int:
        self.stopping.set()
        self.join()
        self.peak_bytes = max(self.peak_bytes, process_rss_bytes())
        return self.peak_bytes


def synthetic_record(index: int) -> tuple[str, str]:
    topic = TOPICS[(index * 7) % len(TOPICS)]
    # A deterministic minority of records share the benchmark query, giving a
    # simple known-relevant set for recall@100 instead of identical documents.
    relevant = index % 23 == 0
    if relevant:
        topic = "quarterly roadmap capacity planning"
    name = f"project-{index:06}-{topic.split()[0]}.md"
    text = (
        f"Project record {index}. Topic: {topic}. Status: {'active' if index % 3 else 'review'}. "
        f"The team reviewed milestones, owners, dependencies, risks, and follow-up decisions. "
        f"Reference {index % 127}; fiscal quarter {index % 4 + 1}; updated by the project working group."
    )
    return name, text


def benchmark(count: int) -> dict[str, object]:
    with tempfile.TemporaryDirectory(prefix="recallx-benchmark-") as temporary:
        os.environ["RECALLX_DATABASE_PATH"] = str(Path(temporary) / "benchmark.sqlite3")
        from recallx_api.storage import begin_scan, finish_scan, search_files, stage_files

        folder = Path(temporary) / "synthetic-library"
        folder.mkdir()
        scan_id = uuid.uuid4().hex
        folder_id, _ = begin_scan(scan_id, folder)
        tracemalloc.start()
        rss = RssSampler()
        rss.start()
        starting_rss = process_rss_bytes()
        start = time.perf_counter()
        relevant_ids: set[int] = set()
        for offset in range(0, count, 500):
            batch = []
            for index in range(offset, min(offset + 500, count)):
                name, text = synthetic_record(index)
                batch.append({
                    "relative_path": f"projects/{name}", "name": name,
                    "extension": "MD", "category": "Code", "size_bytes": 600 + (index * 47) % 95_000,
                    "modified_at": f"2026-{index % 12 + 1:02}-15T12:00:00+00:00",
                    "text_content": text,
                })
                if index % 23 == 0:
                    relevant_ids.add(index + 1)  # SQLite row IDs begin at one in this isolated database.
            stage_files(scan_id, folder_id, batch)
        indexed_at = time.perf_counter()
        finish_scan(scan_id, folder_id, {
            "files_seen": count, "supported_count": count, "unsupported_count": 0,
            "total_bytes": sum(600 + (index * 47) % 95_000 for index in range(count)), "errors_count": 0, "file_types": {"Code": count},
        })
        first_search = time.perf_counter()
        results = search_files('"quarterly roadmap capacity planning"', limit=100)
        searched_at = time.perf_counter()
        cached_search = time.perf_counter()
        cached_results = search_files('"quarterly roadmap capacity planning"', limit=100)
        cache_finished = time.perf_counter()
        _, peak_memory = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_rss = rss.stop()
        result_ids = {int(row["file_id"]) for row in results}
        return {
            "files": count,
            "staging_seconds": round(indexed_at - start, 3),
            "commit_seconds": round(first_search - indexed_at, 3),
            "first_search_seconds": round(searched_at - first_search, 4),
            "cached_search_seconds": round(cache_finished - cached_search, 5),
            "results_returned": len(results),
            "known_relevant_files": len(relevant_ids),
            "recall_at_100": round(len(result_ids & relevant_ids) / len(relevant_ids), 4) if relevant_ids else 1.0,
            "starting_process_rss_bytes": starting_rss,
            "peak_process_rss_bytes": peak_rss,
            "incremental_peak_process_rss_bytes": max(0, peak_rss - starting_rss),
            "peak_python_traced_bytes": peak_memory,
        }


def benchmark_disk_scan(count: int) -> dict[str, object]:
    """Measure real filesystem traversal, hashing, extraction, and SQLite staging."""
    with tempfile.TemporaryDirectory(prefix="recallx-scan-benchmark-") as temporary:
        root = Path(temporary)
        library = root / "library"
        library.mkdir()
        create_started = time.perf_counter()
        for index in range(count):
            name, text = synthetic_record(index)
            directory = library / f"projects-{index // 1000:04}"
            directory.mkdir(exist_ok=True)
            (directory / name.replace(".md", ".txt")).write_text(text, encoding="utf-8")
        created_at = time.perf_counter()

        os.environ["RECALLX_DATABASE_PATH"] = str(root / "recallx.sqlite3")
        from recallx_api import scanner
        from recallx_api.storage import begin_scan, finish_scan, indexed_file_metadata, search_files, stage_files
        scan_id = uuid.uuid4().hex
        folder_id, _ = begin_scan(scan_id, library)
        rss = RssSampler()
        rss.start()
        starting_rss = process_rss_bytes()
        tracemalloc.start()
        scan_started = time.perf_counter()
        result = scanner.scan_folder(str(library), lambda _seen: None, threading.Event(), lambda batch: stage_files(scan_id, folder_id, batch))
        scan_finished = time.perf_counter()
        finish_scan(scan_id, folder_id, result)
        committed_at = time.perf_counter()
        matches = search_files('"quarterly roadmap capacity planning"', limit=100)
        searched_at = time.perf_counter()
        existing_files = {
            path.replace("\\", "/").casefold(): metadata
            for path, metadata in indexed_file_metadata(folder_id).items()
        }
        second_scan_id = uuid.uuid4().hex
        second_folder_id, _ = begin_scan(second_scan_id, library)
        extraction_calls = 0
        original_extract = scanner.extract_content_details

        def count_extractions(path: Path):
            nonlocal extraction_calls
            extraction_calls += 1
            return original_extract(path)

        scanner.extract_content_details = count_extractions
        incremental_started = time.perf_counter()
        try:
            incremental_result = scanner.scan_folder(
                str(library), lambda _seen: None, threading.Event(),
                lambda batch: stage_files(second_scan_id, second_folder_id, batch), existing_files,
            )
        finally:
            scanner.extract_content_details = original_extract
        incremental_finished = time.perf_counter()
        finish_scan(second_scan_id, second_folder_id, incremental_result)
        incremental_committed = time.perf_counter()
        _, peak_python = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        peak_rss = rss.stop()
        return {
            "files_requested": count,
            "files_seen": int(result["files_seen"]),
            "supported_count": int(result["supported_count"]),
            "errors_count": int(result["errors_count"]),
            "fixture_creation_seconds": round(created_at - create_started, 3),
            "scan_extract_and_stage_seconds": round(scan_finished - scan_started, 3),
            "database_commit_seconds": round(committed_at - scan_finished, 3),
            "indexing_files_per_second": round(int(result["supported_count"]) / max(0.000001, scan_finished - scan_started), 1),
            "first_search_seconds": round(searched_at - committed_at, 4),
            "search_results_returned": len(matches),
            "unchanged_rescan_seconds": round(incremental_finished - incremental_started, 3),
            "unchanged_rescan_files_per_second": round(int(incremental_result["supported_count"]) / max(0.000001, incremental_finished - incremental_started), 1),
            "unchanged_rescan_extraction_calls": extraction_calls,
            "unchanged_rescan_commit_seconds": round(incremental_committed - incremental_finished, 3),
            "starting_process_rss_bytes": starting_rss,
            "peak_process_rss_bytes": peak_rss,
            "incremental_peak_process_rss_bytes": max(0, peak_rss - starting_rss),
            "peak_python_traced_bytes": peak_python,
        }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--counts", nargs="+", type=int, default=[1_000, 10_000, 50_000, 100_000])
    parser.add_argument("--scan-counts", nargs="+", type=int, default=[])
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    if any(value < 1 or value > 100_000 for value in [*args.counts, *args.scan_counts]):
        parser.error("Counts must be between 1 and 100000.")
    report = {
        "benchmark": "RecallX synthetic project-document SQLite search and staging",
        "environment": {"platform": platform.platform(), "machine": platform.machine(), "python": platform.python_version(), "sqlite": sqlite3.sqlite_version, "logical_cpu_count": os.cpu_count()},
        "memory_note": "Process RSS is sampled working-set/RSS and includes native SQLite; sampling may miss very brief peaks. Python traced bytes exclude native allocations.",
        "dataset_note": "Deterministic synthetic project documents with varied topics, names, sizes, dates, and a known 1-in-23 relevant subset. This measures SQLite staging/search, not disk extraction, OCR, embeddings, or a user's real files.",
        "runs": [benchmark(count) for count in args.counts],
        "disk_scan_runs": [benchmark_disk_scan(count) for count in args.scan_counts],
    }
    output = json.dumps(report, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(output + "\n", encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
