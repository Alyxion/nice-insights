"""InsightsComponent - Injectable NiceGUI element for debugging."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Any

from nicegui.element import Element

from ..core.config import is_enabled
from ..core.decorators import discover_commands_on_instance
from ..core.registry import InsightsRegistry


class InsightsComponent(Element, component='component.js'):
    """Injectable component that captures browser state and handles commands.

    This component:
    - Intercepts console.log/warn/error in the browser
    - Listens for navigation events
    - Provides screenshot capability via html2canvas
    - Exposes page commands to the debug viewer

    The component is invisible and has no visual representation.
    """

    def __init__(self, page_instance: object | None = None) -> None:
        """Initialize the InsightsComponent.

        Args:
            page_instance: The page class instance to attach commands from
        """
        super().__init__()

        self._page_instance = page_instance
        self._screenshot_future: asyncio.Future | None = None

        # Get client ID from context
        from nicegui import context
        self._ng_client = context.client  # Use _ng_client to avoid conflict with Element._client
        self._client_id = self._ng_client.id
        self._tab_id: str | None = None

        # Register session (tab_id will be updated on connect)
        registry = InsightsRegistry()
        session = registry.register_session(self._client_id)

        # Store component reference in session
        registry.set_session_component(self._client_id, self)

        # Capture tab_id when client connects (tab_id is only available after WebSocket connects)
        self._ng_client.on_connect(lambda: self._on_client_connect())

        # Store page instance reference
        if page_instance:
            session.page_instance = page_instance

        # Discover and store commands
        if page_instance:
            self._commands = discover_commands_on_instance(page_instance)
        else:
            self._commands = {}

        # Register event handlers
        self.on('console_log', self._handle_console_log)
        self.on('navigation', self._handle_navigation)
        self.on('screenshot_ready', self._handle_screenshot_ready)
        self.on('screenshot_error', self._handle_screenshot_error)
        self.on('js_result', self._handle_js_result)

        # Cleanup on disconnect
        context.client.on_disconnect(self._cleanup)

    @property
    def client_id(self) -> str:
        """Get the client ID for this component."""
        return self._client_id

    @property
    def commands(self) -> dict[str, dict[str, Any]]:
        """Get available commands for this page."""
        return self._commands

    def _on_client_connect(self) -> None:
        """Handle client WebSocket connection - capture tab_id."""
        self._tab_id = self._ng_client.tab_id
        if self._tab_id:
            # Update the session with the tab_id
            registry = InsightsRegistry()
            session = registry.get_session(self._client_id)
            if session:
                session.tab_id = self._tab_id
                # Also update tab tracking
                registry.update_tab(self._tab_id, self._client_id)

    def _handle_console_log(self, e: Any) -> None:
        """Store console log from browser."""
        registry = InsightsRegistry()
        registry.add_console_log(self._client_id, {
            'level': e.args.get('level', 'log'),
            'message': e.args.get('message', ''),
            'timestamp': e.args.get('timestamp', ''),
        })

    def _handle_navigation(self, e: Any) -> None:
        """Handle navigation event from browser."""
        registry = InsightsRegistry()
        path = e.args.get('path', '/')
        registry.update_session_path(self._client_id, path, self._page_instance)

    def _handle_screenshot_ready(self, e: Any) -> None:
        """Handle screenshot data from browser."""
        if self._screenshot_future and not self._screenshot_future.done():
            self._screenshot_future.set_result({
                'success': True,
                'data': e.args.get('data'),
                'format': e.args.get('format'),
                'width': e.args.get('width'),
                'height': e.args.get('height'),
            })

    def _handle_screenshot_error(self, e: Any) -> None:
        """Handle screenshot error from browser."""
        if self._screenshot_future and not self._screenshot_future.done():
            self._screenshot_future.set_result({
                'success': False,
                'error': e.args.get('error', 'Unknown error'),
            })

    def _handle_js_result(self, e: Any) -> None:
        """Handle JavaScript execution result."""
        # Store result for retrieval
        session = InsightsRegistry().get_session(self._client_id)
        if session:
            session.custom_state['_last_js_result'] = e.args

    async def capture_screenshot(
        self,
        format: str = 'jpeg',
        quality: float = 0.8,
        timeout: float = 60.0,  # Longer timeout for initial permission prompt
    ) -> dict[str, Any]:
        """Trigger screenshot capture and return result.

        Uses modern-screenshot library for better CSS support (oklch, etc).

        Args:
            format: Image format ('jpeg' or 'png')
            quality: JPEG quality (0-1)
            timeout: Timeout in seconds

        Returns:
            Dict with 'success', 'data' (base64), 'format', 'width', 'height'
            or 'success': False, 'error': str
        """
        from nicegui import Client

        # Find our client
        client = Client.instances.get(self._client_id)
        if not client:
            return {'success': False, 'error': f'Client {self._client_id} not found'}

        mime_type = 'image/png' if format == 'png' else 'image/jpeg'

        # Use Screen Capture API for pixel-perfect screenshots
        # This captures actual rendered pixels, not DOM re-rendering
        js_code = f'''
        (async () => {{
            try {{
                // Check if we already have an active capture stream
                if (!window._insightsScreenStream || !window._insightsScreenStream.active) {{
                    // Request screen capture permission (one-time prompt)
                    // preferCurrentTab hints to capture this tab specifically
                    window._insightsScreenStream = await navigator.mediaDevices.getDisplayMedia({{
                        video: {{
                            displaySurface: 'browser',
                            preferCurrentTab: true,
                        }},
                        audio: false,
                        preferCurrentTab: true,
                        selfBrowserSurface: 'include',
                        systemAudio: 'exclude',
                    }});
                }}

                const stream = window._insightsScreenStream;
                const track = stream.getVideoTracks()[0];
                const settings = track.getSettings();

                // Create video element to capture frame
                const video = document.createElement('video');
                video.srcObject = stream;
                video.muted = true;
                await video.play();

                // Wait for video to be ready
                await new Promise(resolve => {{
                    if (video.readyState >= 2) resolve();
                    else video.onloadeddata = resolve;
                }});

                // Capture frame to canvas
                const canvas = document.createElement('canvas');
                canvas.width = video.videoWidth;
                canvas.height = video.videoHeight;
                const ctx = canvas.getContext('2d');
                ctx.drawImage(video, 0, 0);

                // Convert to data URL
                const dataUrl = canvas.toDataURL('{mime_type}', {quality});

                // Cleanup video element (keep stream for reuse)
                video.pause();
                video.srcObject = null;

                return {{
                    success: true,
                    data: dataUrl,
                    format: '{format}',
                    width: canvas.width,
                    height: canvas.height,
                }};
            }} catch (error) {{
                return {{
                    success: false,
                    error: String(error),
                }};
            }}
        }})()
        '''

        try:
            result = await client.run_javascript(js_code, timeout=timeout)
            if result and isinstance(result, dict):
                return result
            return {'success': False, 'error': 'Invalid response from browser'}
        except TimeoutError:
            return {'success': False, 'error': 'Screenshot timeout - browser did not respond'}
        except Exception as e:
            return {'success': False, 'error': f'Screenshot failed: {e}'}

    def execute_command(self, command_name: str, **kwargs: Any) -> dict[str, Any]:
        """Execute a command on the current page instance.

        Args:
            command_name: Name of the command to execute
            **kwargs: Arguments to pass to the command

        Returns:
            Dict with 'success' and 'result' or 'error'
        """
        if not self._page_instance:
            return {'success': False, 'error': 'No page instance'}

        if command_name not in self._commands:
            return {'success': False, 'error': f'Command {command_name} not found'}

        try:
            method = self._commands[command_name]['method']
            result = method(**kwargs)
            return {'success': True, 'result': result}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    def get_page_info(self) -> None:
        """Request page info from browser (async via JS)."""
        self.run_method('getPageInfo')

    def scroll_to(self, x: int = 0, y: int = 0) -> None:
        """Scroll the page to a specific position."""
        self.run_method('scrollTo', x, y)

    def execute_js(self, code: str) -> None:
        """Execute arbitrary JavaScript in the browser."""
        self.run_method('executeJs', code)

    def _cleanup(self) -> None:
        """Unregister session on disconnect."""
        InsightsRegistry().unregister_session(self._client_id)


# Set the component's JavaScript file path
InsightsComponent._library = str(Path(__file__).parent)  # type: ignore
