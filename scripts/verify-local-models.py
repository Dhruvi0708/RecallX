"""Run real, offline-only RecallX CLIP and faster-whisper acceptance checks.

This script never downloads models. Install optional dependencies and explicitly
approve/install models in RecallX first, then run with non-sensitive fixtures.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import sys
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("HF_HUB_OFFLINE", "1")
os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")
os.environ.setdefault("OMP_NUM_THREADS", "2")

from recallx_api import transcription, visual_search  # noqa: E402


def _rss_bytes() -> int | None:
    try:
        import psutil

        return int(psutil.Process().memory_info().rss)
    except ImportError:
        if sys.platform == "win32":
            import ctypes

            class Counters(ctypes.Structure):
                _fields_ = [("cb", ctypes.c_ulong), ("PageFaultCount", ctypes.c_ulong)] + [
                    (name, ctypes.c_size_t)
                    for name in ("PeakWorkingSetSize", "WorkingSetSize", "QuotaPeakPagedPoolUsage", "QuotaPagedPoolUsage", "QuotaPeakNonPagedPoolUsage", "QuotaNonPagedPoolUsage", "PagefileUsage", "PeakPagefileUsage")
                ]

            counters = Counters()
            counters.cb = ctypes.sizeof(counters)
            if ctypes.windll.psapi.GetProcessMemoryInfo(ctypes.windll.kernel32.GetCurrentProcess(), ctypes.byref(counters), counters.cb):
                return int(counters.WorkingSetSize)
        return None


class PeakRss:
    def __init__(self) -> None:
        self.peak = _rss_bytes()
        self.stop = threading.Event()
        self.thread = threading.Thread(target=self._sample, daemon=True)

    def _sample(self) -> None:
        while not self.stop.wait(0.05):
            value = _rss_bytes()
            if value is not None:
                self.peak = max(self.peak or 0, value)

    def __enter__(self):
        self.thread.start()
        return self

    def __exit__(self, *_args):
        self.stop.set()
        self.thread.join(timeout=1)
        value = _rss_bytes()
        if value is not None:
            self.peak = max(self.peak or 0, value)


def _words(value: str) -> list[str]:
    return re.findall(r"[\w']+", value.casefold(), re.UNICODE)


def word_error_rate(reference: str, hypothesis: str) -> float | None:
    expected, actual = _words(reference), _words(hypothesis)
    if not expected or max(len(expected), len(actual)) > 4000:
        return None
    previous = list(range(len(actual) + 1))
    for row, word in enumerate(expected, 1):
        current = [row]
        for column, candidate in enumerate(actual, 1):
            current.append(min(current[-1] + 1, previous[column] + 1, previous[column - 1] + (word != candidate)))
        previous = current
    return previous[-1] / len(expected)


def run(args: argparse.Namespace) -> dict[str, object]:
    output: dict[str, object] = {"offline_mode": True, "device": "cpu", "models": {}}
    if args.image or args.pair:
        if not visual_search.visual_models_available():
            raise RuntimeError("Verified CLIP artifacts are not installed. Use RecallX Privacy Center to install them first.")
        started = time.perf_counter()
        with PeakRss() as memory:
            visual_search.prepare_clip_models(allow_download=False, threads=2)
            load_seconds = time.perf_counter() - started
            images = {}
            inference = {}
            for image in args.image:
                path = Path(image).expanduser().resolve(strict=True)
                tick = time.perf_counter()
                images[path.name] = visual_search.clip_image_embedding(path)
                inference[path.name] = time.perf_counter() - tick
            evaluations = []
            for item in args.pair:
                query, expected_name = item.split("::", 1)
                tick = time.perf_counter()
                query_vector = visual_search.clip_text_embedding(query)
                scores = sorted(((float(query_vector @ vector), name) for name, vector in images.items()), reverse=True)
                rank = next((index for index, (_, name) in enumerate(scores, 1) if name.casefold() == expected_name.casefold()), None)
                evaluations.append({"query": query, "expected_image": expected_name, "rank": rank, "top_image": scores[0][1] if scores else None, "latency_seconds": time.perf_counter() - tick})
            model_bytes = visual_search.visual_model_cache_bytes()
            output["models"]["clip"] = {"model": visual_search.CLIP_INDEX_MODEL, "verified": True, "load_seconds": load_seconds, "image_latency_seconds": inference, "retrieval_cases": evaluations, "recall_at_1": sum(row["rank"] == 1 for row in evaluations) / len(evaluations) if evaluations else None, "storage_bytes": model_bytes, "process_peak_rss_bytes": memory.peak}

    if args.audio:
        if not transcription.model_is_downloaded() or not transcription._verified_model():
            raise RuntimeError("Verified faster-whisper weights are not installed. Use RecallX Privacy Center in the transcription-enabled build first.")
        audio_path = Path(args.audio).expanduser().resolve(strict=True)
        started = time.perf_counter()
        with PeakRss() as memory:
            result = transcription.transcribe_file(audio_path, threading.Event(), cpu_threads=2)
            elapsed = time.perf_counter() - started
            expected = Path(args.reference).read_text(encoding="utf-8") if args.reference else ""
            first_start = float(result["segments"][0]["start"]) if result["segments"] else None
            output["models"]["faster_whisper"] = {"model": transcription.MODEL_NAME, "revision": transcription.MODEL_REVISION, "verified": True, "audio_path": str(audio_path), "audio_duration_seconds": result["duration_seconds"], "inference_seconds": elapsed, "real_time_factor": elapsed / max(0.001, float(result["duration_seconds"])), "language": result["language"], "segment_count": len(result["segments"]), "first_segment_start_seconds": first_start, "expected_first_segment_start_seconds": args.expected_first_start, "first_segment_start_error_seconds": abs(first_start - args.expected_first_start) if first_start is not None and args.expected_first_start is not None else None, "word_error_rate": word_error_rate(expected, str(result["text"])) if expected else None, "storage_bytes": transcription.model_cache_bytes(), "process_peak_rss_bytes": memory.peak}

    if args.ollama_model:
        base = "http://127.0.0.1:11434"
        try:
            with urllib.request.urlopen(f"{base}/api/tags", timeout=3) as response:
                installed = {item["name"] for item in json.load(response).get("models", [])}
        except (OSError, urllib.error.URLError) as error:
            raise RuntimeError("Ollama is not reachable on loopback. Start the local Ollama app; this script will not install or download it.") from error
        if args.ollama_model not in installed:
            raise RuntimeError(f"The requested Ollama model is not already installed: {args.ollama_model}")
        request = urllib.request.Request(
            f"{base}/api/generate",
            data=json.dumps({"model": args.ollama_model, "prompt": "Reply exactly: RecallX local inference verified.", "stream": False, "options": {"temperature": 0, "num_predict": 20}}).encode("utf-8"),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        started = time.perf_counter()
        with urllib.request.urlopen(request, timeout=180) as response:
            result = json.load(response)
        output["models"]["ollama"] = {
            "model": args.ollama_model, "verified": True,
            "inference_seconds": time.perf_counter() - started,
            "total_duration_ns": result.get("total_duration"),
            "prompt_tokens": result.get("prompt_eval_count"),
            "response_tokens": result.get("eval_count"),
            "test_response": str(result.get("response", "")).strip()[:200],
            "scope": "direct loopback Ollama smoke only; Ask Your Files retrieval scope and citation tests remain manual",
        }

    return output


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", action="append", default=[], help="Local image fixture path (repeatable).")
    parser.add_argument("--pair", action="append", default=[], help="Labeled retrieval case: natural-language query::expected image basename (repeatable).")
    parser.add_argument("--audio", help="Short local audio fixture path.")
    parser.add_argument("--reference", help="UTF-8 reference transcript for WER calculation.")
    parser.add_argument("--expected-first-start", type=float, help="Reference first speech timestamp in seconds.")
    parser.add_argument("--ollama-model", help="Run one real inference against an already-installed loopback model; never downloads a model.")
    args = parser.parse_args()
    if args.pair and not args.image:
        parser.error("--pair requires one or more --image fixtures")
    if args.reference and not args.audio:
        parser.error("--reference requires --audio")
    if not (args.image or args.audio or args.ollama_model):
        parser.error("Provide --image, --audio, and/or --ollama-model; this script never downloads models.")
    try:
        print(json.dumps(run(args), indent=2, ensure_ascii=False))
        return 0
    except Exception as error:
        print(f"Verification failed: {type(error).__name__}: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
