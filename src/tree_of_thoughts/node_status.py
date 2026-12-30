"""Lifecycle states for reasoning graph nodes."""
from enum import Enum

class NodeStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    EXPANDED = "expanded"
    FAILED = "failed"
    SUCCEEDED = "succeeded"
    DEAD_END = "dead_end"
    EXHAUSTED = "exhausted"
    LIMIT_REACHED = "limit_reached"
