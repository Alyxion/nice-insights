"""Nice Insights - Debug and introspection toolkit for NiceGUI applications.

Usage:
    # In your target app
    from nice_insights import command, inject_insights, enable

    # Enable the insights system (reads NICE_INSIGHTS_DEBUG env var)
    enable()

    class MyPage:
        @command(description='Refresh the data')
        def refresh(self):
            ...

        def build(self):
            ui.label('Hello')
            inject_insights(self)  # No-op if disabled

    # Run the debug viewer separately:
    # python -m nice_insights.viewer
"""

from __future__ import annotations

__version__ = "0.1.0"

from .core.config import config, is_enabled, InsightsConfig
from .core.decorators import command, discover_commands_on_class, stance, discover_stances
from .injectable.injector import inject_insights, auto_inject, register_pages


def enable() -> None:
    """Enable the nice-insights system.

    This registers the API routes and prepares the system for use.
    Only has effect when NICE_INSIGHTS_DEBUG=1 is set.

    Call this once at app startup, before ui.run().

    Example:
        from nice_insights import enable

        if __name__ == '__main__':
            enable()
            ui.run()
    """
    if not is_enabled():
        return

    from pathlib import Path
    from nicegui import app

    # Serve vendored JS libraries
    vendor_path = Path(__file__).parent / 'injectable' / 'vendor'
    app.add_static_files('/_insights/vendor', str(vendor_path))

    from .api import register_api_routes
    register_api_routes()


__all__ = [
    # Version
    '__version__',
    # Config
    'config',
    'is_enabled',
    'InsightsConfig',
    # Decorators
    'command',
    'discover_commands_on_class',
    'stance',
    'discover_stances',
    # Injection
    'inject_insights',
    'auto_inject',
    'register_pages',
    # Enable
    'enable',
]
