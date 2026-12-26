import threading
import time

import pytest

import app.libs.phonetic_mapping.workers as workers
from app.libs.phonetic_mapping.processor import MappingResult


@pytest.mark.parametrize(
    ("requested", "task_count", "cpu_count", "expected"),
    [
        (None, 20, 4, 4),
        (None, 2, 8, 2),
        (16, 20, 4, 4),
        (8, 20, 2, 4),
        (2, 20, 8, 2),
        (None, 0, 8, 0),
    ],
)
def test_resolve_max_workers(requested, task_count, cpu_count, expected) -> None:
    assert workers.resolve_max_workers(requested, task_count, cpu_count) == expected


@pytest.mark.parametrize("requested", [0, -1])
def test_resolve_max_workers_rejects_non_positive_values(requested) -> None:
    with pytest.raises(ValueError, match="at least 1"):
        workers.resolve_max_workers(requested, 10, 4)


def test_process_words_preserves_input_order_and_runs_concurrently(monkeypatch) -> None:
    monkeypatch.setattr(workers.os, "cpu_count", lambda: 4)
    lock = threading.Lock()
    active = 0
    peak_active = 0

    def fake_process_word(item: tuple[int, str]) -> MappingResult:
        nonlocal active, peak_active
        index, word = item
        with lock:
            active += 1
            peak_active = max(peak_active, active)
        time.sleep(0.03 * (5 - index))
        with lock:
            active -= 1
        return MappingResult(index, word, f"/{word}/", f"mapped-{word}")

    monkeypatch.setattr(workers, "process_word", fake_process_word)

    results, effective_workers = workers.process_words(
        ["one", "two", "three", "four"],
        max_workers=4,
    )

    assert effective_workers == 4
    assert [result.word for result in results] == ["one", "two", "three", "four"]
    assert [result.index for result in results] == [1, 2, 3, 4]
    assert peak_active > 1
    assert peak_active <= 4


def test_process_words_clamps_requests_above_four(monkeypatch) -> None:
    monkeypatch.setattr(workers.os, "cpu_count", lambda: 8)
    monkeypatch.setattr(
        workers,
        "process_word",
        lambda item: MappingResult(item[0], item[1], "/test/", "mapped"),
    )
    _, effective_workers = workers.process_words(["a", "b", "c", "d", "e"], 99)
    assert effective_workers == 4


def test_process_words_empty_input() -> None:
    results, effective_workers = workers.process_words([], max_workers=4)

    assert results == []
    assert effective_workers == 0
