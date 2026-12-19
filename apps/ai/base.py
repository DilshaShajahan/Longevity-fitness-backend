"""Provider-agnostic contract for the AI summary service."""
from __future__ import annotations

from abc import ABC, abstractmethod

from .schemas import AssessmentSnapshot


class AIServiceError(Exception):
    """Raised by a generator when a summary cannot be produced.

    The report task records the message on the report and marks it FAILED.
    """


class SummaryGenerator(ABC):
    """Interface every summary provider (mock, hosted LLM, ...) must implement."""

    @abstractmethod
    def generate_summary(self, snapshot: AssessmentSnapshot) -> str:
        """Return a human-readable plain-text summary for the assessment."""
