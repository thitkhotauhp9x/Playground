"""Stable max-priority queue."""
import heapq
import itertools
import math
from ._queue_entry import _QueueEntry

class PriorityQueue:
    """Max-priority queue; ties are resolved FIFO."""

    def __init__(self) -> None:
        self._heap: list[_QueueEntry] = []
        self._sequence = itertools.count()

    def push(self, node_id: str, score: float) -> None:
        if not math.isfinite(score):
            raise ValueError(f"Score must be finite, got {score!r}.")
        heapq.heappush(
            self._heap,
            _QueueEntry(priority=-score, sequence=next(self._sequence), node_id=node_id),
        )

    def pop_best(self) -> str:
        if not self._heap:
            raise IndexError("PriorityQueue is empty.")
        return heapq.heappop(self._heap).node_id

    def is_empty(self) -> bool:
        return not self._heap

    def __len__(self) -> int:
        return len(self._heap)
