"""Core data models for OpenA11y audits and fixes."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Severity(str, Enum):
    """WCAG issue impact severity."""

    CRITICAL = "critical"
    SERIOUS = "serious"
    MODERATE = "moderate"
    MINOR = "minor"

    @property
    def penalty(self) -> int:
        """Score deduction weight per issue."""
        return {
            Severity.CRITICAL: 15,
            Severity.SERIOUS: 10,
            Severity.MODERATE: 5,
            Severity.MINOR: 2,
        }[self]


@dataclass(frozen=True)
class RuleInfo:
    """Metadata describing an accessibility rule."""

    rule_id: str
    title: str
    wcag: str
    severity: Severity
    description: str
    suggestion: str


@dataclass(frozen=True)
class Issue:
    """A single accessibility finding in an HTML file."""

    rule_id: str
    severity: Severity
    wcag: str
    message: str
    suggestion: str
    file_path: str
    line: int
    column: int = 1
    snippet: str = ""


@dataclass(frozen=True)
class FileReport:
    """Audit result for a single HTML file."""

    file_path: str
    issues: list[Issue] = field(default_factory=list)
    score: int = 100


@dataclass(frozen=True)
class AuditSummary:
    """Aggregated audit result across one or more files."""

    files: list[FileReport]
    total_issues: int
    average_score: int
    counts_by_severity: dict[str, int]


@dataclass(frozen=True)
class FixChange:
    """Represents a proposed or applied auto-fix."""

    file_path: str
    rule_id: str
    line: int
    description: str


@dataclass(frozen=True)
class FileFixPreview:
    """Proposed auto-fix diff preview for a single file."""

    file_path: str
    original_text: str
    updated_text: str
    changes: list[FixChange]
    unified_diff: str
