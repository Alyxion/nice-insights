"""Configuration for nice-insights."""

from __future__ import annotations

import os
from dataclasses import dataclass


def is_enabled() -> bool:
    """Check if insights is enabled via environment variable.

    Set NICE_INSIGHTS_DEBUG=1 to enable debugging features.
    """
    return os.environ.get('NICE_INSIGHTS_DEBUG', '').lower() in ('1', 'true', 'yes')


@dataclass
class InsightsConfig:
    """Configuration settings for nice-insights."""

    enabled: bool = False
    viewer_port: int = 8082
    target_port: int = 8080
    log_buffer_size: int = 1000  # Max console logs to retain per session

    def __post_init__(self) -> None:
        """Update enabled status from environment."""
        self.enabled = is_enabled()


# Global config instance
config = InsightsConfig()
