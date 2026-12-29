"""Typed observations extracted from Oxford IPA and grapheme alignment."""
from dataclasses import dataclass
from typing import Literal

Stress = Literal["primary", "secondary", "unstressed", "unknown"]

@dataclass(frozen=True, slots=True)
class MatrixObservation:
    """One aligned spelling occurrence and its IPA realization."""
    word: str
    ipa: str
    grapheme: str
    phoneme: str
    grapheme_start: int
    grapheme_end: int
    ipa_start: int
    ipa_end: int
    occurrence_index: int
    variant_index: int = 0
    stress: Stress = "unknown"

@dataclass(frozen=True, slots=True)
class ExtractionIssue:
    """A regex occurrence that cannot be assigned to a complete alignment span."""
    word: str
    start: int
    end: int
    reason: str

@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """All observations and issues produced for one pronunciation variant."""
    observations: tuple[MatrixObservation, ...]
    issues: tuple[ExtractionIssue, ...]
