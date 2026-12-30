"""Evaluation protocol used by best-first search."""
from typing import Protocol

class Evaluation(Protocol):
    score: float
