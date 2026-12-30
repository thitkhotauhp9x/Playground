"""Search resource limits."""
from dataclasses import dataclass

@dataclass(frozen=True, slots=True)
class SearchLimits:
    max_expansions: int = 100
    max_nodes: int = 1000
    max_depth: int = 20

    def __post_init__(self) -> None:
        if self.max_expansions < 0 or self.max_nodes < 1 or self.max_depth < 0:
            raise ValueError("Search limits must be non-negative (max_nodes >= 1).")
