"""Entry point for the debug viewer application."""

from __future__ import annotations

from nicegui import app, ui, core

from ..core.config import config
from .api import router as viewer_router, set_viewer_context
from .layout import ViewerLayout

# Global layout reference for API access
_layout: ViewerLayout | None = None


def run_viewer(
    target_url: str = 'http://localhost:8080',
    port: int | None = None,
    show: bool = False,
    reload: bool = False,
) -> None:
    """Run the debug viewer application.

    This starts a separate NiceGUI app that embeds the target app
    in an iframe and provides debugging tools.

    The viewer exposes API endpoints at /_viewer/* for MCP integration:
    - GET /_viewer/screenshot - capture screenshot via screen capture
    - GET /_viewer/state - get app state (auto-selects newest session)
    - GET /_viewer/logs - get console logs
    - GET /_viewer/stances - list stances
    - GET /_viewer/stances/{id}/execute - execute stance
    - GET /_viewer/commands - list commands
    - GET /_viewer/commands/{name}/execute - execute command

    Note: For CLI usage with reload support, use `python -m nice_insights.viewer`.
    This function is for programmatic use where you control the process.

    Args:
        target_url: URL of the target NiceGUI app to debug
        port: Port to run the viewer on (default: 8082)
        show: Whether to open browser automatically (default: False)
        reload: Whether to enable hot-reload (default: False for library use)
    """
    global _layout
    viewer_port = port or config.viewer_port

    # Set target URL in API module before routes are registered
    set_viewer_context(None, target_url)

    # Register viewer API routes with NiceGUI's FastAPI app
    core.app.include_router(viewer_router)

    @ui.page('/')
    def viewer_page() -> None:
        global _layout
        _layout = ViewerLayout(target_url=target_url)
        _layout.build()
        # Update context with layout reference
        set_viewer_context(_layout, target_url)

    ui.run(
        port=viewer_port,
        title='Nice Insights - Debug Viewer',
        show=show,
        reload=reload,
        dark=True,
        uvicorn_reload_includes='*.py,*.js,*.css',
    )
