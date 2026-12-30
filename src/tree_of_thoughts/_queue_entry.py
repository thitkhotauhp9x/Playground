"""Internal priority queue entry."""
from dataclasses import dataclass, field

@dataclass(order=True, frozen=True, slots=True)
class _QueueEntry:
    priority: float
    sequence: int
    node_id: str = field(compare=False)
