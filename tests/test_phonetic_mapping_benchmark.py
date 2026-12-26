import app.libs.phonetic_mapping.benchmark as benchmark
from app.libs.phonetic_mapping.processor import MappingResult


def test_benchmark_compares_worker_counts_without_network(monkeypatch) -> None:
    requested_counts = []

    def fake_process_words(words: list[str], max_workers: int):
        requested_counts.append(max_workers)
        return [
            MappingResult(1, "cat", "kæt", "mapped"),
            MappingResult(2, "unknown", "Not found", "missing"),
            MappingResult(3, "broken", "Lookup error", "error", "TimeoutError"),
        ], max_workers

    ticks = iter([0.0, 1.0, 1.0, 3.0, 3.0, 6.0, 6.0, 10.0])
    monkeypatch.setattr(benchmark, "process_words", fake_process_words)
    monkeypatch.setattr(benchmark.time, "perf_counter", lambda: next(ticks))

    results = benchmark.benchmark_worker_counts(
        ["cat", "unknown", "broken"],
        worker_counts=(1, 2, 3, 4),
    )

    assert requested_counts == [1, 2, 3, 4]
    assert [result.effective_workers for result in results] == [1, 2, 3, 4]
    assert all(result.words_total == 3 for result in results)
    assert all(result.words_succeeded == 2 for result in results)
    assert all(result.words_failed == 1 for result in results)
    assert all(result.words_not_found == 1 for result in results)
    assert all(result.rate_limit_responses == 0 for result in results)
    assert [result.elapsed_seconds for result in results] == [1.0, 2.0, 3.0, 4.0]


def test_benchmark_rejects_worker_count_above_four() -> None:
    import pytest

    with pytest.raises(ValueError, match="between 1 and 4"):
        benchmark.benchmark_worker_counts(["cat"], worker_counts=(5,))
