"""Development runner for the viewer with hot-reload support.

Run directly with: python nice_insights/viewer/run.py

This script has NO main guard, which is required for NiceGUI's reload to work.
For programmatic use, import from nice_insights.viewer.app instead.
"""

from __future__ import annotations

import os

from nicegui import ui

from nice_insights.viewer.layout import ViewerLayout

# Configuration from environment (set by wrapper script or defaults)
_target_url = os.environ.get('NICE_INSIGHTS_TARGET', 'http://localhost:8080')
_port = int(os.environ.get('NICE_INSIGHTS_PORT', '8082'))


@ui.page('/')
def viewer_page() -> None:
    ViewerLayout(target_url=_target_url).build()


# No guard! Required for NiceGUI reload to work.
ui.run(
    port=_port,
    title='Nice Insights - Debug Viewer',
    show=False,
    reload=True,
    dark=True,
)
