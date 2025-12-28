"""Injectable component for nice-insights."""

from .component import InsightsComponent
from .injector import inject_insights

__all__ = [
    'InsightsComponent',
    'inject_insights',
]
