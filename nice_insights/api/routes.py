"""FastAPI route definitions for nice-insights API."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .handlers import InsightsAPIHandler
from .models import (
    AppStateResponse,
    ClearLogsResponse,
    CommandRequest,
    CommandResponse,
    ConsoleLogsResponse,
    HierarchyResponse,
    PagesResponse,
    ScreenshotRequest,
    ScreenshotResponse,
    SessionListResponse,
    SessionResponse,
    StanceExecuteRequest,
    StanceExecuteResponse,
    StancesResponse,
    TabListResponse,
)

router = APIRouter(prefix='/_insights', tags=['insights'])


@router.get('/sessions', response_model=SessionListResponse)
async def list_sessions() -> SessionListResponse:
    """List all active client sessions.

    Each session includes a tab_id that identifies the browser tab.
    The tab_id persists across page refreshes within the same browser tab.
    """
    return InsightsAPIHandler.list_sessions()


@router.get('/tabs', response_model=TabListResponse)
async def list_tabs() -> TabListResponse:
    """List all tracked browser tabs.

    Tabs provide a more stable identifier than sessions - they persist
    across page refreshes. Use tab_id to group related sessions.
    """
    return InsightsAPIHandler.list_tabs()


@router.get('/sessions/{client_id}', response_model=SessionResponse)
async def get_session(client_id: str) -> SessionResponse:
    """Get details for a specific session."""
    session = InsightsAPIHandler.get_session(client_id)
    if not session:
        raise HTTPException(status_code=404, detail=f'Session {client_id} not found')
    return session


@router.post('/sessions/{client_id}/command', response_model=CommandResponse)
async def execute_command(client_id: str, request: CommandRequest) -> CommandResponse:
    """Execute a command on a specific session."""
    return await InsightsAPIHandler.execute_command(
        client_id,
        request.command_name,
        request.args,
    )


@router.get('/sessions/{client_id}/logs', response_model=ConsoleLogsResponse)
async def get_console_logs(
    client_id: str,
    limit: int = 100,
    level: str | None = None,
    offset: int = 0,
) -> ConsoleLogsResponse:
    """Get console logs for a session."""
    return InsightsAPIHandler.get_console_logs(client_id, limit, level, offset)


@router.delete('/sessions/{client_id}/logs', response_model=ClearLogsResponse)
async def clear_console_logs(client_id: str) -> ClearLogsResponse:
    """Clear console logs for a session."""
    return InsightsAPIHandler.clear_console_logs(client_id)


@router.get('/sessions/{client_id}/screenshot', response_model=ScreenshotResponse)
async def capture_screenshot(
    client_id: str,
    format: str = 'jpeg',
    quality: float = 0.8,
) -> ScreenshotResponse:
    """Capture a screenshot of the session's current view."""
    return await InsightsAPIHandler.capture_screenshot(client_id, format, quality)


@router.get('/sessions/{client_id}/state', response_model=AppStateResponse)
async def get_app_state(client_id: str) -> AppStateResponse:
    """Get the app state for a session."""
    return InsightsAPIHandler.get_app_state(client_id)


@router.get('/sessions/{client_id}/hierarchy', response_model=HierarchyResponse)
async def get_hierarchy(client_id: str) -> HierarchyResponse:
    """Get the element hierarchy for a session.

    Returns a tree structure of NiceGUI elements in the session.
    """
    return InsightsAPIHandler.get_hierarchy(client_id)


@router.get('/sessions/{client_id}/navigate')
async def navigate_session(client_id: str, path: str) -> dict:
    """Navigate a session to a new path.

    Args:
        client_id: The session to navigate
        path: The path to navigate to (e.g., '/settings')
    """
    return await InsightsAPIHandler.navigate_session(client_id, path)


@router.get('/sessions/{client_id}/viewport')
async def get_viewport(client_id: str) -> dict:
    """Get viewport dimensions from the target app.

    Returns width, height, scroll position, and device pixel ratio.
    """
    return await InsightsAPIHandler.get_viewport(client_id)


@router.get('/sessions/{client_id}/click')
async def click_at(client_id: str, x: int, y: int) -> dict:
    """Simulate a click at coordinates in the target app.

    Args:
        client_id: The session to click in
        x: X coordinate (pixels from left)
        y: Y coordinate (pixels from top)
    """
    return await InsightsAPIHandler.click_at(client_id, x, y)


@router.get('/sessions/{client_id}/rightclick')
async def right_click_at(client_id: str, x: int, y: int) -> dict:
    """Simulate a right-click at coordinates in the target app.

    Args:
        client_id: The session to right-click in
        x: X coordinate (pixels from left)
        y: Y coordinate (pixels from top)
    """
    return await InsightsAPIHandler.right_click_at(client_id, x, y)


@router.get('/sessions/{client_id}/scroll')
async def scroll_at(
    client_id: str,
    x: int,
    y: int,
    delta_x: float = 0,
    delta_y: float = 0,
) -> dict:
    """Simulate a scroll at coordinates in the target app.

    Args:
        client_id: The session to scroll in
        x: X coordinate where scroll occurs
        y: Y coordinate where scroll occurs
        delta_x: Horizontal scroll amount (positive = right)
        delta_y: Vertical scroll amount (positive = down)
    """
    return await InsightsAPIHandler.scroll_at(client_id, x, y, delta_x, delta_y)


@router.get('/pages', response_model=PagesResponse)
async def list_pages() -> PagesResponse:
    """List all registered pages and their commands."""
    return InsightsAPIHandler.list_pages()


@router.get('/stances', response_model=StancesResponse)
async def list_stances() -> StancesResponse:
    """List all registered stances.

    Stances are predefined page states that can be executed and screenshotted.
    Use this endpoint to discover available stances for testing.
    """
    return InsightsAPIHandler.list_stances()


@router.get('/stances/{stance_id}/execute', response_model=StanceExecuteResponse)
async def execute_stance(
    stance_id: str,
    wait: float = 0.3,
) -> StanceExecuteResponse:
    """Execute a stance to bring the app into a specific state.

    Returns the session_id which can then be used to capture a screenshot:
        GET /_insights/sessions/{session_id}/screenshot

    Args:
        stance_id: The unique identifier of the stance to execute
        wait: Wait time after stance execution for UI to update (default 0.3s)
    """
    return await InsightsAPIHandler.execute_stance(
        stance_id=stance_id,
        wait=wait,
    )


def register_api_routes() -> None:
    """Register API routes with the NiceGUI app.

    Call this at app startup to enable the insights API endpoints.
    Routes are registered at /_insights/* prefix.

    Example:
        from nice_insights.api import register_api_routes

        if __name__ == '__main__':
            register_api_routes()
            ui.run()
    """
    from ..core.config import is_enabled

    if not is_enabled():
        return

    from nicegui import core
    core.app.include_router(router)
