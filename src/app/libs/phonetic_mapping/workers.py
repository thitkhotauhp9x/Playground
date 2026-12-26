"""Bounded concurrent execution for independent phonetic lookups."""

import os
from concurrent.futures import ThreadPoolExecutor

from .processor import MappingResult, process_word

DEFAULT_MAX_WORKERS = 4
HARD_MAX_WORKERS = 8


def resolve_max_workers(
    requested: int | None,
    task_count: int,
    cpu_count: int | None = None,
) -> int:
    """Resolve a safe worker count bounded by configuration and workload."""
    if task_count < 0:
        raise ValueError("task_count must not be negative")
    if requested is not None and requested < 1:
        raise ValueError("max_workers must be at least 1")

    available_cpus = max(1, cpu_count if cpu_count is not None else (os.cpu_count() or 1))
    resource_limit = min(HARD_MAX_WORKERS, available_cpus * 2)

    if requested is None:
        configured_limit = min(DEFAULT_MAX_WORKERS, resource_limit)
    else:
        configured_limit = min(requested, resource_limit, HARD_MAX_WORKERS)

    return min(configured_limit, task_count) if task_count else 0


def process_words(
    words: list[str],
    max_workers: int | None = None,
) -> tuple[list[MappingResult], int]:
    """Process words concurrently while preserving their input order."""
    worker_count = resolve_max_workers(max_workers, len(words))
    if not words:
        return [], worker_count

    indexed_words = list(enumerate(words, start=1))
    with ThreadPoolExecutor(max_workers=worker_count) as executor:
        results = list(executor.map(process_word, indexed_words))

    return results, worker_count
