"""Core infrastructure for nice-insights."""

from .config import config, is_enabled, InsightsConfig
from .registry import InsightsRegistry, SessionInfo, PageInfo, StanceInfo
from .decorators import (
    command,
    discover_commands_on_class,
    stance,
    discover_stances,
    discover_stances_on_instance,
)

__all__ = [
    'config',
    'is_enabled',
    'InsightsConfig',
    'InsightsRegistry',
    'SessionInfo',
    'PageInfo',
    'StanceInfo',
    'command',
    'discover_commands_on_class',
    'stance',
    'discover_stances',
    'discover_stances_on_instance',
]
