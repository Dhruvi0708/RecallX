"""Evaluate deterministic alpha relevance judgments against RecallX's local lexical search."""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import shutil
import statistics
import sys
import tempfile
import time
import uuid
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
import platform
import sqlite3
from typing import Any


ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "docs" / "benchmarks" / "alpha-search-evaluation.json"
DEFAULT_OUTPUT = ROOT / "docs" / "benchmarks" / "alpha-search-results-2026-12-13.json"


def _metrics(ranked: list[str], relevant: set[str]) -> dict[str, float]:
    if not relevant:
        return {"precision_at_5": 0.0, "precision_at_10": 0.0, "recall_at_10": 0.0,
                "recall_at_100": 0.0, "mrr": 0.0, "ndcg_at_10": 0.0}
    hits = [1 if file_id in relevant else 0 for file_id in ranked]
    first = next((i for i, hit in enumerate(hits, 1) if hit), None)
    dcg = sum(hit / math.log2(rank + 1) for rank, hit in enumerate(hits[:10], 1))
    ideal_count = min(len(relevant), 10)
    idcg = sum(1 / math.log2(rank + 1) for rank in range(1, ideal_count + 1))
    return {
        "precision_at_5": sum(hits[:5]) / 5,
        "precision_at_10": sum(hits[:10]) / 10,
        "recall_at_10": sum(hits[:10]) / len(relevant),
        "recall_at_100": sum(hits[:100]) / len(relevant),
        "mrr": 1 / first if first else 0.0,
        "ndcg_at_10": dcg / idcg if idcg else 0.0,
    }


def _percentile(values: list[float], percentile: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, math.ceil(percentile * len(ordered)) - 1)
    return ordered[index]


def _load_dataset() -> dict[str, Any]:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    ids = {item["id"] for item in dataset["documents"]}
    for query in dataset["queries"]:
        unknown = set(query["relevant"]) - ids
        if unknown:
            raise ValueError(f"Query {query['id']} labels unknown documents: {sorted(unknown)}")
    return dataset


def _index_fixture(storage: Any, data: dict[str, Any], temp: Path) -> dict[str, str]:
    by_folder: dict[str, list[dict[str, Any]]] = {}
    folder_paths: dict[str, str] = {}
    for doc in data["documents"]:
        by_folder.setdefault(doc["folder"], []).append(doc)
    file_id_by_doc: dict[str, str] = {}
    for folder_name, docs in by_folder.items():
        folder_slug = folder_name.replace("/", "_").replace(" ", "_")
        folder_path = temp / "synthetic-library" / folder_slug
        folder_path.mkdir(parents=True, exist_ok=True)
        scan_id = uuid.uuid4().hex
        folder_id, _ = storage.begin_scan(scan_id, folder_path)
        folder_paths[folder_name] = folder_id
        rows = []
        for doc in docs:
            modified = datetime.fromisoformat(doc["modified"] + "T12:00:00+00:00").isoformat()
            rows.append({
                "relative_path": doc["name"], "name": doc["name"], "extension": doc["extension"],
                "category": doc["category"], "size_bytes": doc["size"], "modified_at": modified,
                "text_content": doc["text"], "ocr_lines": [doc["text"]] if doc["extension"] in {"png", "jpg"} else [],
                "dominant_color": doc.get("color"), "page_texts": [doc["text"]],
                "content_hash": f"synthetic-{doc['id']}",
            })
        storage.stage_files(scan_id, folder_id, rows)
        storage.finish_scan(scan_id, folder_id, {
            "files_seen": len(rows), "supported_count": len(rows), "unsupported_count": 0,
            "total_bytes": sum(int(row["size_bytes"]) for row in rows), "errors_count": 0,
            "file_types": dict(Counter(str(row["extension"]) for row in rows)),
        })
        with storage._connect() as connection:
            found = connection.execute("SELECT id, name FROM files WHERE folder_id=?", (folder_id,)).fetchall()
            names = {str(row["name"]): str(row["id"]) for row in found}
        for doc in docs:
            file_id_by_doc[doc["id"]] = names[doc["name"]]
    return {"folder_ids": folder_paths, "file_ids": file_id_by_doc}


def _evaluate(storage: Any, data: dict[str, Any], split: str, ids: dict[str, Any], relaxed_fallback: bool = False, retriever: Any = None) -> dict[str, Any]:
    included = [query for query in data["queries"] if query["split"] == split]
    if retriever is not None:
        included = [query for query in included if query["q"].strip()]
    answerable = [query for query in included if query["relevant"]]
    no_result = [query for query in included if not query["relevant"]]
    per_query: list[dict[str, Any]] = []
    latency_ms: list[float] = []
    aggregate: dict[str, list[float]] = {key: [] for key in ("precision_at_5", "precision_at_10", "recall_at_10", "recall_at_100", "mrr", "ndcg_at_10")}
    empty_query_false_positives = 0
    fallback_queries = 0
    for query in included:
        filters = dict(query.get("filters", {}))
        folder = filters.pop("folder", None)
        folder_id = ids["folder_ids"].get(folder) if folder else None
        kwargs = {
            "folder_id": folder_id, "limit": 100,
            "category": filters.get("category"),
            "modified_after": filters.get("modified_after"), "modified_before": filters.get("modified_before"),
            "min_size": filters.get("min_size"), "max_size": filters.get("max_size"),
            "extension": filters.get("extension"), "dominant_color": filters.get("dominant_color"),
        }
        query_text = query["q"]
        # Use the uncached production SQLite/FTS query to record request latency.
        samples: list[float] = []
        ranked: list[str] = []
        for _ in range(9):
            started = time.perf_counter_ns()
            if retriever is None:
                results = storage._search_files_uncached(query_text, allow_relaxed_fallback=relaxed_fallback, **kwargs)
            else:
                results = retriever(query_text, **{key: value for key, value in kwargs.items() if key != "limit"}, file_ids=None)
            used_fallback = any(bool(row.get("relaxed_match")) for row in results)
            elapsed = (time.perf_counter_ns() - started) / 1_000_000
            samples.append(elapsed)
            ranked = [next(key for key, value in ids["file_ids"].items() if value == str(row["file_id"])) for row in results]
        if used_fallback:
            fallback_queries += 1
        latency_ms.extend(samples)
        relevant = set(query["relevant"])
        metrics = _metrics(ranked, relevant)
        if relevant:
            for key, value in metrics.items():
                aggregate[key].append(value)
        elif ranked:
            empty_query_false_positives += 1
        per_query.append({
            "id": query["id"], "kind": query["kind"], "q": query_text,
            "relevant_count": len(relevant), "returned_count": len(ranked),
            "top_file_ids": ranked[:10], "metrics": metrics,
            "latency_ms_p50": round(_percentile(samples, 0.50), 3),
            "latency_ms_p95": round(_percentile(samples, 0.95), 3),
        })
    summary = {key: round(statistics.fmean(values), 4) if values else 0.0 for key, values in aggregate.items()}
    summary.update({
        "query_count": len(included), "answerable_query_count": len(answerable),
        "no_result_query_count": len(no_result),
        "empty_query_false_positive_count": empty_query_false_positives,
        "relaxed_fallback_query_count": fallback_queries,
        "latency_ms_p50": round(_percentile(latency_ms, 0.50), 3),
        "latency_ms_p95": round(_percentile(latency_ms, 0.95), 3),
        "latency_samples": len(latency_ms),
    })
    return {"summary": summary, "queries": per_query}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--cached-semantic-model", type=Path, help="Copy an existing semantic-model cache into the disposable fixture and run semantic and hybrid search offline.")
    args = parser.parse_args()
    data = _load_dataset()
    with tempfile.TemporaryDirectory(prefix="recallx-alpha-search-eval-") as scratch:
        temp = Path(scratch)
        os.environ["RECALLX_DATABASE_PATH"] = str(temp / "alpha-eval.sqlite3")
        sys.path.insert(0, str(ROOT / "backend"))
        from recallx_api import storage

        ids = _index_fixture(storage, data, temp)
        # Keep keyword evaluation isolated in this disposable database. No model
        # setup or download is attempted; semantic and hybrid are explicitly reported.
        results = {
            "dataset": data["name"], "dataset_file": "docs/benchmarks/alpha-search-evaluation.json",
            "seed": data["seed"], "generated_at": datetime.now(timezone.utc).isoformat(),
            "environment": {"platform": platform.platform(), "processor": platform.processor(),
                            "python": platform.python_version(), "sqlite": sqlite3.sqlite_version,
                            "logical_cpus": os.cpu_count()},
            "method": "SQLite FTS5 production lexical search, uncached; 9 timed repetitions/query",
            "fixture_documents": len(data["documents"]),
            "methods": {
                "keyword_before": {
                    "description": "Baseline: conjunctive SQLite FTS5 matching with the existing close-spelling typo fallback.",
                    "train": _evaluate(storage, data, "train", ids), "heldout": _evaluate(storage, data, "heldout", ids),
                },
                "keyword_after_bounded_relaxed_fallback": {
                    "description": "Production challenger: after a strict and typo-tolerant miss on plain prose, remove stopwords, search OR terms, and retain candidates with at least two matched terms. Explicit phrase and Boolean queries stay strict.",
                    "train": _evaluate(storage, data, "train", ids, relaxed_fallback=True),
                    "heldout": _evaluate(storage, data, "heldout", ids, relaxed_fallback=True),
                },
                "semantic": {"status": "not run: no approved semantic model/index in disposable evaluation database; no download attempted"},
                "hybrid": {"status": "not run: semantic model/index unavailable; no download attempted"},
            },
            "metric_definitions": {
                "precision_at_k": "Relevant documents in first k divided by k (short lists are zero-padded).",
                "recall_at_k": "Relevant documents in first k divided by all labeled relevant documents for that query.",
                "mrr": "Reciprocal rank of the first relevant result; zero if none is returned.",
                "ndcg_at_10": "Binary relevance gain, logarithmic discount, normalized by the ideal top 10.",
                "aggregate": "Unweighted mean over answerable queries; no-result queries are separately counted as false positives.",
                "latency": "Uncached request durations including query parsing, SQLite FTS execution, row conversion and relevance explanation generation; percentiles use nearest-rank.",
            },
        }
        if args.cached_semantic_model:
            from fastapi import BackgroundTasks
            from recallx_api import embeddings
            from recallx_api import main as api

            source = args.cached_semantic_model.resolve(strict=True)
            if not source.is_dir():
                parser.error("--cached-semantic-model must point to an existing cache directory")
            shutil.copytree(source, embeddings.model_cache_path(), ignore=shutil.ignore_patterns(".locks"))
            embeddings.configure_runtime(offline_mode=True)
            from benchmark_library import RssSampler

            rss = RssSampler()
            rss.start()
            started = time.perf_counter()
            tasks = BackgroundTasks()
            job_id = api.start_semantic_index(tasks)["job_id"]
            try:
                asyncio.run(tasks())
                index = api.get_semantic_index_job(job_id)
                if index["status"] != "complete":
                    raise RuntimeError(f"Offline semantic indexing failed: {index}")
                results["semantic_fixture"] = {
                    "model": embeddings.MODEL_NAME,
                    "offline": True,
                    "indexed_files": index["indexed_files"],
                    "passages": index["passage_count"],
                    "index_seconds": round(time.perf_counter() - started, 3),
                }
                for name, retriever in (("semantic", api.search_semantically), ("hybrid", api.search_hybrid)):
                    results["methods"][name] = {
                        "description": "Local model and production search handler. Filter-only queries are excluded because this route requires query text.",
                        **{split: _evaluate(storage, data, split, ids, retriever=retriever) for split in ("train", "heldout")},
                    }
            finally:
                peak = rss.stop()
            results["semantic_fixture"]["peak_process_rss_bytes"] = peak
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(json.dumps(results, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(json.dumps({"output": str(args.output), "documents": results["fixture_documents"],
                      "train_before": results["methods"]["keyword_before"]["train"]["summary"],
                      "train_after": results["methods"]["keyword_after_bounded_relaxed_fallback"]["train"]["summary"],
                      "heldout_before": results["methods"]["keyword_before"]["heldout"]["summary"],
                      "heldout_after": results["methods"]["keyword_after_bounded_relaxed_fallback"]["heldout"]["summary"]}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
