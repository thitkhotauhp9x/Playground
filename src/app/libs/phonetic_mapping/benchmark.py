"""Opt-in live benchmark for Oxford lookup worker counts.

Run explicitly with a newline-delimited word list:
python -m app.libs.phonetic_mapping.benchmark words.txt --max-words 10
This contacts Oxford once per word for each worker count being measured.
"""

import argparse
import json
import time
from dataclasses import asdict, dataclass
from pathlib import Path

from app.libs.dictionaries.request_control import REQUEST_METRICS

from .workers import HARD_MAX_WORKERS, process_words


@dataclass(frozen=True, slots=True)
class BenchmarkResult:
    """Performance and correctness measurements for one worker count."""

    requested_workers: int
    effective_workers: int
    words_total: int
    words_succeeded: int
    words_failed: int
    words_not_found: int
    http_retries: int
    rate_limit_responses: int
    network_retries: int
    elapsed_seconds: float
    words_per_second: float


def benchmark_worker_counts(
    words: list[str],
    worker_counts: tuple[int, ...] = (1, 2, 3, 4),
) -> list[BenchmarkResult]:
    """Benchmark identical input words with each requested worker count."""
    results: list[BenchmarkResult] = []
    for worker_count in worker_counts:
        if not 1 <= worker_count <= HARD_MAX_WORKERS:
            raise ValueError(f"worker counts must be between 1 and {HARD_MAX_WORKERS}")

        REQUEST_METRICS.reset()
        started_at = time.perf_counter()
        word_results, effective_workers = process_words(words, worker_count)
        elapsed_seconds = time.perf_counter() - started_at
        metrics = REQUEST_METRICS.snapshot()
        succeeded = sum(result.error is None for result in word_results)
        not_found = sum(result.phonetic == "Not found" for result in word_results)
        total = len(word_results)
        results.append(
            BenchmarkResult(
                requested_workers=worker_count,
                effective_workers=effective_workers,
                words_total=total,
                words_succeeded=succeeded,
                words_failed=total - succeeded,
                words_not_found=not_found,
                http_retries=metrics["http_retries"],
                rate_limit_responses=metrics["rate_limit_responses"],
                network_retries=metrics["network_retries"],
                elapsed_seconds=round(elapsed_seconds, 3),
                words_per_second=round(total / elapsed_seconds, 3)
                if elapsed_seconds > 0
                else 0.0,
            )
        )
    return results


def main() -> None:
    """Run a live benchmark from a text file containing one word per line."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("words_file", type=Path)
    parser.add_argument("--max-words", type=int, default=10)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()

    if args.max_words < 1:
        parser.error("--max-words must be at least 1")

    words = [
        line.strip()
        for line in args.words_file.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ][: args.max_words]
    if not words:
        parser.error("the input file contains no words")

    report = {
        "words_file": args.words_file.name,
        "words_benchmarked_per_configuration": len(words),
        "note": (
            "Live Oxford requests are made once per word for each worker count. "
            "The four-worker ceiling and shared request pacing remain active."
        ),
        "results": [asdict(result) for result in benchmark_worker_counts(words)],
    }
    rendered = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        args.output.write_text(rendered + "\n", encoding="utf-8")
    print(rendered)


if __name__ == "__main__":
    main()
