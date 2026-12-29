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


@dataclass(frozen=True, slots=True)
class MatrixCell:
    """A configured cell in the 6 × 9 spelling-to-phoneme matrix."""
    grapheme: str
    phoneme: str
    tier: Literal["P", "U"]



@dataclass(frozen=True, slots=True)
class ClassifiedObservation:
    """An observation assigned to one matrix coordinate."""
    observation: MatrixObservation
    row: int
    column: int
    tier: Literal["P", "U"]



@dataclass(frozen=True, slots=True)
class UnclassifiedObservation:
    """An observation that has no exact configured matrix cell."""
    observation: MatrixObservation
    reason: str



@dataclass(frozen=True, slots=True)
class ClassificationResult:
    """Classified and unclassified observations; neither category is discarded."""
    classified: tuple[ClassifiedObservation, ...]
    unclassified: tuple[UnclassifiedObservation, ...]



@dataclass(frozen=True, slots=True)
class MatrixDefinition:
    """Matrix layout. None marks an invalid or unused position.

    Cell definitions must be transcribed from the approved source matrix.
    """
    cells: tuple[tuple[MatrixCell | None, ...], ...]

    def __post_init__(self) -> None:
        if len(self.cells) != 6:
            raise ValueError("Matrix must contain exactly 6 rows")
        if any(len(row) != 9 for row in self.cells):
            raise ValueError("Every matrix row must contain exactly 9 columns")
        defined = [cell for row in self.cells for cell in row if cell is not None]
        if len(defined) != 51:
            raise ValueError("Matrix must contain exactly 51 defined cells")
        keys = [(cell.grapheme.casefold(), cell.phoneme) for cell in defined]
        if len(keys) != len(set(keys)):
            raise ValueError("Matrix contains duplicate grapheme–phoneme cells")
@dataclass(frozen=True, slots=True)
class CellStatistics:
    """Corpus statistics for one defined matrix cell."""
    row: int
    column: int
    grapheme: str
    phoneme: str
    tier: Literal["P", "U"]
    occurrence_count: int
    unique_word_count: int
    pronunciation_variant_count: int
    occurrence_percentage: float
    unique_word_percentage: float
    examples: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MatrixStatistics:
    """Aggregated counts with explicit denominators."""
    cells: tuple[CellStatistics, ...]
    total_occurrences: int
    total_unique_words: int
    total_pronunciation_variants: int
    unclassified_observation_count: int