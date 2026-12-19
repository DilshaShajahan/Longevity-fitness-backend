"""Resolve the configured summary generator.

Swapping providers is a configuration change: set ``AI_SUMMARY_GENERATOR`` to the
dotted path of any class implementing :class:`apps.ai.base.SummaryGenerator`.
"""
from __future__ import annotations

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.utils.module_loading import import_string

from .base import SummaryGenerator


def get_summary_generator() -> SummaryGenerator:
    path = getattr(settings, "AI_SUMMARY_GENERATOR", "apps.ai.mock.MockSummaryGenerator")
    try:
        cls = import_string(path)
    except ImportError as exc:
        raise ImproperlyConfigured(f"AI_SUMMARY_GENERATOR '{path}' could not be imported.") from exc
    if not (isinstance(cls, type) and issubclass(cls, SummaryGenerator)):
        raise ImproperlyConfigured(f"AI_SUMMARY_GENERATOR '{path}' must subclass SummaryGenerator.")
    return cls()
