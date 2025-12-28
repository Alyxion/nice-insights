"""Viewer API endpoints for MCP integration.

The viewer exposes a simplified API that:
- Always uses the newest/hottest session automatically
- Uses GET requests for everything (MCP-friendly)
- Provides screenshot via the viewer's screen capture

Commands are queued and executed by a timer in the NiceGUI context.
"""

from __future__ import annotations

import asyncio
import time
from typing import Any

import httpx
from fastapi import APIRouter, Query
from fastapi.responses import JSONResponse

router = APIRouter(prefix='/_viewer', tags=['viewer'])

# Global reference to the viewer layout (set by app.py)
_viewer_layout = None
_target_url = 'http://localhost:8080'

# Command queue for executing in NiceGUI context
_command_queue: list[dict] = []
_command_results: dict[str, dict] = {}  # command_id -> result


def set_viewer_context(layout: Any, target_url: str) -> None:
    """Set the viewer layout and target URL for API access."""
    global _viewer_layout, _target_url
    _viewer_layout = layout
    _target_url = target_url


def queue_command(command_type: str, **kwargs) -> str:
    """Queue a command to be executed in NiceGUI context. Returns command ID."""
    command_id = f'{command_type}_{time.time()}'
    _command_queue.append({
        'id': command_id,
        'type': command_type,
        'kwargs': kwargs,
        'queued_at': time.time(),
    })
    return command_id


def get_command_result(command_id: str, timeout: float = 10.0) -> dict | None:
    """Wait for and retrieve a command result."""
    start = time.time()
    while time.time() - start < timeout:
        if command_id in _command_results:
            result = _command_results.pop(command_id)
            return result
        time.sleep(0.05)
    return None


async def get_command_result_async(command_id: str, timeout: float = 10.0) -> dict | None:
    """Async version - wait for and retrieve a command result."""
    start = time.time()
    while time.time() - start < timeout:
        if command_id in _command_results:
            result = _command_results.pop(command_id)
            return result
        await asyncio.sleep(0.05)
    return None


async def process_command_queue_async() -> None:
    """Process queued commands in NiceGUI context. Called by timer in layout."""
    from nicegui import ui, Client

    while _command_queue:
        cmd = _command_queue.pop(0)
        cmd_id = cmd['id']
        cmd_type = cmd['type']
        kwargs = cmd['kwargs']

        try:
            if cmd_type == 'screenshot':
                await _execute_screenshot_async(cmd_id, kwargs)
            else:
                _command_results[cmd_id] = {'error': f'Unknown command type: {cmd_type}'}
        except Exception as e:
            _command_results[cmd_id] = {'error': str(e)}


async def _execute_screenshot_async(cmd_id: str, kwargs: dict) -> None:
    """Execute screenshot capture using the viewer's client."""
    from nicegui import Client

    if not _viewer_layout or not _viewer_layout.screen_capture_active:
        _command_results[cmd_id] = {
            'success': False,
            'error': 'Screen capture not active',
        }
        return

    # Find the viewer's client
    viewer_client = None
    for client in Client.instances.values():
        if client.has_socket_connection:
            viewer_client = client
            break

    if not viewer_client:
        _command_results[cmd_id] = {
            'success': False,
            'error': 'No viewer client connected',
        }
        return

    format_type = kwargs.get('format', 'jpeg')
    quality = kwargs.get('quality', 0.85)

    js_code = f'''
    (async () => {{
        try {{
            const stream = window._viewerScreenStream;
            if (!stream || !stream.active) {{
                return {{ success: false, error: 'No active screen capture stream' }};
            }}

            const video = document.createElement('video');
            video.srcObject = stream;
            video.muted = true;
            await video.play();

            await new Promise(resolve => {{
                if (video.readyState >= 2) resolve();
                else video.onloadeddata = resolve;
            }});

            const canvas = document.createElement('canvas');
            canvas.width = video.videoWidth;
            canvas.height = video.videoHeight;
            const ctx = canvas.getContext('2d');
            ctx.drawImage(video, 0, 0);

            const mimeType = '{format_type}' === 'png' ? 'image/png' : 'image/jpeg';
            const dataUrl = canvas.toDataURL(mimeType, {quality});

            video.pause();
            video.srcObject = null;

            return {{
                success: true,
                data: dataUrl,
                format: '{format_type}',
                width: canvas.width,
                height: canvas.height,
            }};
        }} catch (error) {{
            return {{ success: false, error: String(error) }};
        }}
    }})()
    '''

    try:
        result = await viewer_client.run_javascript(js_code, timeout=10)
        _command_results[cmd_id] = result or {'success': False, 'error': 'No response'}
    except Exception as e:
        _command_results[cmd_id] = {'success': False, 'error': str(e)}


async def _get_newest_session() -> str | None:
    """Get the newest living session ID from the target app."""
    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            # Try tabs first (more stable)
            response = await client.get(f'{_target_url}/_insights/tabs')
            if response.status_code == 200:
                data = response.json()
                tabs = data.get('tabs', [])
                if tabs:
                    # Tabs are already sorted by last_seen (newest first)
                    return tabs[0].get('current_session_id')

            # Fall back to sessions
            response = await client.get(f'{_target_url}/_insights/sessions')
            if response.status_code == 200:
                data = response.json()
                sessions = data.get('sessions', [])
                if sessions:
                    # Return first (newest) session
                    return sessions[0].get('client_id')
    except Exception:
        pass
    return None


async def _proxy_get(path: str, params: dict | None = None) -> dict:
    """Proxy a GET request to the target app."""
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(f'{_target_url}{path}', params=params)
            return response.json()
    except Exception as e:
        return {'error': str(e)}


@router.get('/status')
async def get_status() -> JSONResponse:
    """Get viewer and connection status."""
    session_id = await _get_newest_session()
    return JSONResponse({
        'viewer_active': _viewer_layout is not None,
        'screen_capture_active': _viewer_layout.screen_capture_active if _viewer_layout else False,
        'target_url': _target_url,
        'session_id': session_id,
        'has_session': session_id is not None,
    })


@router.get('/screenshot')
async def capture_screenshot(
    format: str = Query('jpeg', description='Image format: jpeg or png'),
    quality: float = Query(0.85, description='JPEG quality 0-1'),
) -> JSONResponse:
    """Capture screenshot of the target app via screen capture.

    Uses the viewer's screen capture stream for pixel-perfect screenshots.
    Returns base64-encoded image data.
    """
    if not _viewer_layout:
        return JSONResponse({'success': False, 'error': 'Viewer not initialized. Open http://localhost:8082 first.'})

    if not _viewer_layout.screen_capture_active:
        return JSONResponse({
            'success': False,
            'error': 'Screen capture not active. Open viewer and click Setup Capture.',
        })

    # Queue the screenshot command
    cmd_id = queue_command('screenshot', format=format, quality=quality)

    # Wait for result
    result = await get_command_result_async(cmd_id, timeout=15.0)

    if result:
        return JSONResponse(result)
    return JSONResponse({'success': False, 'error': 'Screenshot timeout'})


@router.get('/state')
async def get_state() -> JSONResponse:
    """Get app state of the newest session."""
    session_id = await _get_newest_session()
    if not session_id:
        return JSONResponse({'error': 'No active session'})

    return JSONResponse(await _proxy_get(f'/_insights/sessions/{session_id}/state'))


@router.get('/logs')
async def get_logs(
    limit: int = Query(100, description='Max logs to return'),
    level: str | None = Query(None, description='Filter by level: log, warn, error'),
) -> JSONResponse:
    """Get console logs of the newest session."""
    session_id = await _get_newest_session()
    if not session_id:
        return JSONResponse({'logs': [], 'total': 0})

    params = {'limit': limit}
    if level:
        params['level'] = level

    return JSONResponse(
        await _proxy_get(f'/_insights/sessions/{session_id}/logs', params)
    )


@router.get('/logs/clear')
async def clear_logs() -> JSONResponse:
    """Clear console logs of the newest session."""
    session_id = await _get_newest_session()
    if not session_id:
        return JSONResponse({'success': False, 'error': 'No active session'})

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.delete(
                f'{_target_url}/_insights/sessions/{session_id}/logs'
            )
            return JSONResponse(response.json())
    except Exception as e:
        return JSONResponse({'success': False, 'error': str(e)})


@router.get('/hierarchy')
async def get_hierarchy() -> JSONResponse:
    """Get element hierarchy of the newest session."""
    session_id = await _get_newest_session()
    if not session_id:
        return JSONResponse({'client_id': None, 'root_elements': []})

    return JSONResponse(
        await _proxy_get(f'/_insights/sessions/{session_id}/hierarchy')
    )


@router.get('/pages')
async def list_pages() -> JSONResponse:
    """List all registered pages."""
    return JSONResponse(await _proxy_get('/_insights/pages'))


@router.get('/stances')
async def list_stances() -> JSONResponse:
    """List all available stances."""
    return JSONResponse(await _proxy_get('/_insights/stances'))


@router.get('/stances/{stance_id}/execute')
async def execute_stance(
    stance_id: str,
    wait: float = Query(0.5, description='Wait time after execution'),
    screenshot: bool = Query(True, description='Capture screenshot after'),
) -> JSONResponse:
    """Execute a stance and optionally capture screenshot."""
    # Execute the stance
    result = await _proxy_get(
        f'/_insights/stances/{stance_id}/execute',
        {'wait': wait}
    )

    if not result.get('success'):
        return JSONResponse(result)

    # Optionally capture screenshot
    if screenshot and _viewer_layout and _viewer_layout.screen_capture_active:
        await asyncio.sleep(0.2)  # Small delay for UI to settle
        screenshot_result = await capture_screenshot()
        result['screenshot'] = screenshot_result.body.decode() if hasattr(screenshot_result, 'body') else None

    return JSONResponse(result)


@router.get('/commands')
async def list_commands() -> JSONResponse:
    """List commands available on the newest session."""
    session_id = await _get_newest_session()
    if not session_id:
        return JSONResponse({'commands': []})

    result = await _proxy_get(f'/_insights/sessions/{session_id}')
    return JSONResponse({'commands': result.get('commands', [])})


@router.get('/commands/{command_name}/execute')
async def execute_command(
    command_name: str,
) -> JSONResponse:
    """Execute a command on the newest session."""
    session_id = await _get_newest_session()
    if not session_id:
        return JSONResponse({'success': False, 'error': 'No active session'})

    # POST to target app (commands require POST)
    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                f'{_target_url}/_insights/sessions/{session_id}/command',
                json={'command_name': command_name, 'args': {}},
            )
            return JSONResponse(response.json())
    except Exception as e:
        return JSONResponse({'success': False, 'error': str(e)})
