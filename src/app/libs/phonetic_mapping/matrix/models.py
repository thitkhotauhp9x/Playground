"""Typed observations and source-backed matrix definitions."""
from dataclasses import dataclass
from typing import Literal

Stress = Literal["primary", "secondary", "unstressed", "unknown"]
Tier = Literal["P", "U"]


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
    has_silent_final_e: bool = False


@dataclass(frozen=True, slots=True)
class ExtractionIssue:
    """A variant-specific regex occurrence that needs extraction review.

    variant_index is zero-based and identifies the IPA variant on the source
    MappingResult. alignment_segments contains the ordered spelling/IPA
    pairs overlapping this issue, so diagnostics can be audited without
    reconstructing the alignment from another artifact.
    """
    word: str
    start: int
    end: int
    reason: str
    variant_index: int = 0
    ipa: str = ""
    grapheme: str = ""
    alignment_segments: tuple[tuple[str, str], ...] = ()
    matched_segments: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True, slots=True)
class ExtractionResult:
    """All observations and issues produced for one pronunciation variant."""
    observations: tuple[MatrixObservation, ...]
    issues: tuple[ExtractionIssue, ...]


@dataclass(frozen=True, slots=True)
class MatrixCell:
    """One spelling-pattern position and all its source-listed P/U pronunciations."""
    id: str
    grapheme: str
    label: str
    tier_p: tuple[str, ...]
    tier_u: tuple[str, ...]
    groups: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class MatrixDefinition:
    """The approved six-by-nine source matrix; None marks an unused position."""
    cells: tuple[tuple[MatrixCell | None, ...], ...]

    def __post_init__(self) -> None:
        if len(self.cells) != 6:
            raise ValueError("Matrix must contain exactly 6 rows")
        if any(len(row) != 9 for row in self.cells):
            raise ValueError("Every matrix row must contain exactly 9 columns")
        defined = [cell for row in self.cells for cell in row if cell is not None]
        if len(defined) != 51:
            raise ValueError("Matrix must contain exactly 51 defined cells")
        ids = [cell.id.casefold() for cell in defined]
        if len(ids) != len(set(ids)):
            raise ValueError("Matrix contains duplicate cell IDs")
        graphemes = [cell.grapheme.casefold() for cell in defined]
        if len(graphemes) != len(set(graphemes)):
            raise ValueError("Matrix contains duplicate grapheme patterns")
        if any(not cell.tier_p and not cell.tier_u for cell in defined):
            raise ValueError("Every defined cell must contain at least one P or U pronunciation")


@dataclass(frozen=True, slots=True)
class ClassifiedObservation:
    """An observation assigned to a matrix coordinate and source tier."""
    observation: MatrixObservation
    row: int
    column: int
    tier: Tier
    matched_rule: str


@dataclass(frozen=True, slots=True)
class UnclassifiedObservation:
    """An observation that has no exact configured matrix pronunciation."""
    observation: MatrixObservation
    reason: str


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    """Classified and unclassified observations; neither category is discarded."""
    classified: tuple[ClassifiedObservation, ...]
    unclassified: tuple[UnclassifiedObservation, ...]


@dataclass(frozen=True, slots=True)
class PhonemeStatistics:
    """Observed IPA realization within one matrix cell."""
    phoneme: str
    tier: Tier
    occurrence_count: int
    unique_word_count: int


@dataclass(frozen=True, slots=True)
class CellStatistics:
    """Corpus statistics for one defined matrix cell."""
    row: int
    column: int
    cell_id: str
    grapheme: str
    label: str
    tier_p_occurrence_count: int
    tier_u_occurrence_count: int
    occurrence_count: int
    unique_word_count: int
    pronunciation_variant_count: int
    occurrence_percentage: float
    unique_word_percentage: float
    phonemes: tuple[PhonemeStatistics, ...]
    examples: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class MatrixStatistics:
    """Aggregated counts with explicit denominators."""
    cells: tuple[CellStatistics, ...]
    total_occurrences: int
    total_unique_words: int
    total_pronunciation_variants: int
    unclassified_observation_count: int
