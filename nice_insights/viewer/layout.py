"""Main layout for the debug viewer."""

from __future__ import annotations

import asyncio
import time

import httpx
from nicegui import ui

from .components import ScreenCapture
from .panels import (
    CommandsPanel,
    HierarchyPanel,
    LogsPanel,
    PagesPanel,
    StancesPanel,
    StatePanel,
)


class ViewerLayout:
    """Main layout for the debug viewer application.

    Layout:
    - Top bar: session selector, view toggle, refresh
    - Left drawer: stances, pages, element tree
    - Main area: screenshot (default) or iframe
    - Bottom panel: commands, logs, state tabs (collapsible)
    """

    def __init__(self, target_url: str = 'http://localhost:8080') -> None:
        """Initialize the viewer layout."""
        self.target_url = target_url
        self.api_base = target_url
        self.selected_tab: str | None = None  # Tab ID (stable)
        self.selected_session: str | None = None  # Session ID (for API calls)
        self.tabs: list[dict] = []
        self.sessions: list[dict] = []
        self.pages: list[dict] = []  # Registered pages
        self.view_mode: str = 'screenshot'  # 'screenshot' or 'iframe'
        self.screenshot_data: str | None = None
        self.screenshot_width: int = 0  # Original screenshot width
        self.screenshot_height: int = 0  # Original screenshot height
        self.viewport_width: int = 0  # Target viewport width (CSS pixels)
        self.viewport_height: int = 0  # Target viewport height (CSS pixels)
        self.screen_capture_active: bool = False  # Whether screen capture is set up
        self._screen_capture: ScreenCapture | None = None  # Custom component reference
        self._last_log_count: int = 0  # Track console logs for notifications
        self._log_notify_rate: float = 1.0  # Max notifications per second
        self._last_notify_time: float = 0

    def build(self) -> None:
        """Build the viewer layout."""
        ui.dark_mode(True)

        ui.add_head_html('''
        <style>
            .insights-header { background: #1e293b !important; }
            .insights-drawer { background: #0f172a !important; }
            .insights-panel { background: #1e293b; }
            .view-toggle .q-btn--active { background: #3b82f6 !important; }
        </style>
        ''')

        # Header
        with ui.header().classes('insights-header items-center px-4 gap-4'):
            # Drawer toggle
            ui.button(icon='menu', on_click=lambda: self.drawer.toggle()).props(
                'flat round dense'
            ).classes('text-white')

            ui.label('Nice Insights').classes('text-xl font-bold text-white')

            ui.space()

            # Connection status
            self.status_indicator = ui.icon('circle').classes('text-gray-500')
            self.status_label = ui.label('Connecting...').classes(
                'text-sm text-gray-400'
            )

            ui.separator().props('vertical').classes('mx-2')

            # Tab selector (more stable than session)
            ui.label('Tab:').classes('text-gray-400 text-sm')
            self.tab_select = ui.select(
                options={},
                on_change=self._on_tab_change,
            ).classes('w-48').props('dark dense')

            ui.separator().props('vertical').classes('mx-2')

            # Screen capture setup button
            self.capture_btn = ui.button(
                'Setup Capture',
                icon='screen_share',
                on_click=self._setup_screen_capture,
            ).props('flat dense').classes('text-white')
            self.capture_status = ui.icon('circle').classes('text-gray-500 text-xs')

            ui.separator().props('vertical').classes('mx-2')

            # Pages dropdown
            ui.label('Page:').classes('text-gray-400 text-sm')
            self.page_select = ui.select(
                options={},
                on_change=self._on_page_change,
            ).classes('w-40').props('dark dense')

            ui.separator().props('vertical').classes('mx-2')

            # View mode toggle
            with ui.button_group().classes('view-toggle'):
                ui.button(
                    icon='photo_camera',
                    on_click=lambda: self._set_view_mode('screenshot'),
                ).props('flat dense').tooltip('Screenshot view')
                ui.button(
                    icon='web',
                    on_click=lambda: self._set_view_mode('iframe'),
                ).props('flat dense').tooltip('Iframe view')

            # Refresh button
            ui.button(icon='refresh', on_click=self._refresh_all).props(
                'flat round dense'
            ).classes('text-white').tooltip('Refresh')

        # Left Drawer - stances and element tree
        with ui.left_drawer(value=True).classes('insights-drawer') as self.drawer:
            with ui.scroll_area().classes('w-full h-full'):
                with ui.column().classes('w-full gap-4 p-2'):
                    # Stances section
                    self._build_stances_panel()

                    ui.separator()

                    # Hierarchy section
                    self._build_hierarchy_panel()

        # Main content area with splitter between screenshot and bottom panel
        with ui.splitter(horizontal=True, value=70).classes(
            'w-full'
        ).style('height: calc(100vh - 120px)') as self.main_splitter:
            # Top: Screenshot/iframe view (no scroll - image scales to fit)
            with self.main_splitter.before:
                with ui.element('div').classes(
                    'w-full h-full bg-gray-900 screenshot-container'
                ).style('overflow: hidden;'):
                    self._build_main_view()

            # Bottom: Debug tabs with scroll
            with self.main_splitter.after:
                with ui.column().classes('w-full h-full gap-0 bg-gray-800'):
                    with ui.tabs().classes('w-full').props('dense') as bottom_tabs:
                        self.commands_tab = ui.tab('Commands', icon='terminal')
                        self.logs_tab = ui.tab('Logs', icon='article')
                        self.state_tab = ui.tab('State', icon='data_object')

                    with ui.scroll_area().classes('w-full flex-grow'):
                        with ui.tab_panels(bottom_tabs, value=self.commands_tab).classes(
                            'w-full h-full'
                        ):
                            with ui.tab_panel(self.commands_tab).classes('p-2'):
                                self._build_commands_panel()
                            with ui.tab_panel(self.logs_tab).classes('p-2'):
                                self._build_logs_panel()
                            with ui.tab_panel(self.state_tab).classes('p-2'):
                                self._build_state_panel()

        # Footer
        with ui.footer().classes('insights-header px-4 py-1'):
            ui.label(f'Target: {self.target_url}').classes('text-gray-500 text-xs')
            ui.space()
            ui.label('Nice Insights v0.1').classes('text-gray-600 text-xs')

        # Timers
        ui.timer(0.5, self._refresh_sessions, once=True)
        ui.timer(0.5, self._refresh_pages, once=True)
        ui.timer(2.0, self._refresh_sessions)
        ui.timer(5.0, self._refresh_pages)
        ui.timer(3.0, self._auto_refresh_screenshot)
        ui.timer(1.0, self._check_console_logs)
        ui.timer(0.1, self._process_api_commands)  # Process MCP API commands

    @ui.refreshable
    def _build_main_view(self) -> None:
        """Build the main view area."""
        if self.view_mode == 'iframe':
            ui.html(f'''
                <iframe
                    src="{self.target_url}"
                    style="width: 100%; height: 100%; border: none;"
                    id="target-iframe"
                    allow="accelerometer; camera; encrypted-media; geolocation; gyroscope; microphone"
                ></iframe>
            ''')
        else:
            # Screenshot view using custom ScreenCapture component
            self._screen_capture = ScreenCapture(
                on_click=self._on_screen_capture_click,
                on_right_click=self._on_screen_capture_right_click,
                on_scroll=self._on_screen_capture_scroll,
                on_capture_started=self._on_capture_started,
                on_capture_stopped=self._on_capture_stopped,
                on_frame_captured=self._on_frame_captured,
            ).classes('w-full h-full')

    def _on_screen_capture_click(
        self, image_x: int, image_y: int, image_width: int, image_height: int
    ) -> None:
        """Handle click on screen capture - forward to target app."""
        asyncio.create_task(
            self._forward_click(image_x, image_y, image_width, image_height)
        )

    async def _forward_click(
        self, image_x: int, image_y: int, image_width: int, image_height: int
    ) -> None:
        """Forward click to target app with coordinate transformation."""
        if not self.selected_session:
            ui.notify('No session selected', type='warning')
            return

        # Fetch viewport dimensions if not cached
        if not self.viewport_width:
            await self._fetch_viewport_dimensions()

        # Transform to viewport coordinates (CSS pixels) by scaling
        if image_width and self.viewport_width:
            scale_x = self.viewport_width / image_width
            scale_y = self.viewport_height / image_height
            x = int(image_x * scale_x)
            y = int(image_y * scale_y)
        else:
            x = image_x
            y = image_y

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{self.selected_session}/click',
                    params={'x': x, 'y': y},
                )
                data = response.json()
                if data.get('success'):
                    # Wait briefly and capture new screenshot
                    await asyncio.sleep(0.3)
                    await self._refresh_screen_capture()
        except Exception as e:
            ui.notify(f'Click error: {e}', type='negative')

    def _on_screen_capture_right_click(
        self, image_x: int, image_y: int, image_width: int, image_height: int
    ) -> None:
        """Handle right-click on screen capture - forward to target app."""
        asyncio.create_task(
            self._forward_right_click(image_x, image_y, image_width, image_height)
        )

    async def _forward_right_click(
        self, image_x: int, image_y: int, image_width: int, image_height: int
    ) -> None:
        """Forward right-click to target app with coordinate transformation."""
        if not self.selected_session:
            return

        if not self.viewport_width:
            await self._fetch_viewport_dimensions()

        if image_width and self.viewport_width:
            scale_x = self.viewport_width / image_width
            scale_y = self.viewport_height / image_height
            x = int(image_x * scale_x)
            y = int(image_y * scale_y)
        else:
            x = image_x
            y = image_y

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.get(
                    f'{self.api_base}/_insights/sessions/{self.selected_session}/rightclick',
                    params={'x': x, 'y': y},
                )
                # Refresh after right-click in case a context menu appears
                await asyncio.sleep(0.3)
                await self._refresh_screen_capture()
        except Exception:
            pass  # Silent fail for right-click

    def _on_screen_capture_scroll(
        self,
        image_x: int,
        image_y: int,
        image_width: int,
        image_height: int,
        delta_x: float,
        delta_y: float,
    ) -> None:
        """Handle scroll on screen capture - forward to target app."""
        asyncio.create_task(
            self._forward_scroll(image_x, image_y, image_width, image_height, delta_x, delta_y)
        )

    async def _forward_scroll(
        self,
        image_x: int,
        image_y: int,
        image_width: int,
        image_height: int,
        delta_x: float,
        delta_y: float,
    ) -> None:
        """Forward scroll to target app with coordinate transformation."""
        if not self.selected_session:
            return

        if not self.viewport_width:
            await self._fetch_viewport_dimensions()

        if image_width and self.viewport_width:
            scale_x = self.viewport_width / image_width
            scale_y = self.viewport_height / image_height
            x = int(image_x * scale_x)
            y = int(image_y * scale_y)
        else:
            x = image_x
            y = image_y

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.get(
                    f'{self.api_base}/_insights/sessions/{self.selected_session}/scroll',
                    params={'x': x, 'y': y, 'delta_x': delta_x, 'delta_y': delta_y},
                )
                # Refresh after scroll to show new content
                await asyncio.sleep(0.1)
                await self._refresh_screen_capture()
        except Exception:
            pass  # Silent fail for scroll

    def _on_capture_started(self) -> None:
        """Handle screen capture started."""
        self.screen_capture_active = True
        self.capture_btn.props('color=positive')
        self.capture_btn.set_text('Capturing')
        self.capture_status.classes(remove='text-gray-500 text-red-500')
        self.capture_status.classes(add='text-green-500')
        ui.notify('Screen capture ready!', type='positive')

    def _on_capture_stopped(self) -> None:
        """Handle screen capture stopped."""
        self.screen_capture_active = False
        self.capture_btn.props(remove='color=positive')
        self.capture_btn.set_text('Setup Capture')
        self.capture_status.classes(remove='text-green-500')
        self.capture_status.classes(add='text-gray-500')

    def _on_frame_captured(self, width: int, height: int) -> None:
        """Handle frame captured - store dimensions."""
        self.screenshot_width = width
        self.screenshot_height = height

    async def _refresh_screen_capture(self) -> None:
        """Capture a new frame from the screen capture component."""
        if self._screen_capture and self.screen_capture_active:
            await self._screen_capture.capture_frame()

    @ui.refreshable
    def _build_stances_panel(self) -> None:
        """Build the stances panel in drawer."""
        StancesPanel(
            api_base=self.api_base,
            get_session=lambda: self.selected_session,
            on_stance_executed=self._on_stance_executed,
        ).build()

    @ui.refreshable
    def _build_pages_panel(self) -> None:
        """Build the pages panel in drawer."""
        PagesPanel(
            api_base=self.api_base,
            target_url=self.target_url,
            on_navigate=self._navigate_to_page,
        ).build()

    @ui.refreshable
    def _build_hierarchy_panel(self) -> None:
        """Build the hierarchy panel in drawer."""
        HierarchyPanel(
            api_base=self.api_base,
            get_session=lambda: self.selected_session,
        ).build()

    @ui.refreshable
    def _build_commands_panel(self) -> None:
        """Build the commands panel."""
        CommandsPanel(
            api_base=self.api_base,
            get_session=lambda: self.selected_session,
        ).build()

    @ui.refreshable
    def _build_logs_panel(self) -> None:
        """Build the logs panel."""
        LogsPanel(
            api_base=self.api_base,
            get_session=lambda: self.selected_session,
        ).build()

    @ui.refreshable
    def _build_state_panel(self) -> None:
        """Build the state panel."""
        StatePanel(
            api_base=self.api_base,
            get_session=lambda: self.selected_session,
        ).build()

    def _set_view_mode(self, mode: str) -> None:
        """Set the view mode."""
        if self.view_mode != mode:
            self.view_mode = mode
            self._build_main_view.refresh()

    async def _refresh_sessions(self) -> None:
        """Fetch active tabs and sessions from API."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                # Fetch both tabs and sessions
                tabs_resp = await client.get(f'{self.api_base}/_insights/tabs')
                sessions_resp = await client.get(f'{self.api_base}/_insights/sessions')

                if tabs_resp.status_code == 200 and sessions_resp.status_code == 200:
                    tabs_data = tabs_resp.json()
                    sessions_data = sessions_resp.json()

                    self.tabs = tabs_data.get('tabs', [])
                    self.sessions = sessions_data.get('sessions', [])

                    self.status_indicator.classes(remove='text-gray-500 text-red-500')
                    self.status_indicator.classes(add='text-green-500')
                    self.status_label.set_text(f'{len(self.tabs)} tab(s)')

                    # Build options: prefer tabs, but include sessions without tabs
                    options = {}

                    # First, add all tabs
                    for t in self.tabs:
                        tab_id = t['tab_id']
                        path = t.get('current_path', '/')
                        short_id = tab_id[:8] if len(tab_id) > 8 else tab_id
                        options[f'tab:{tab_id}'] = f'Tab {short_id}... ({path})'

                    # Then add sessions that don't have a tab_id
                    for s in self.sessions:
                        if not s.get('tab_id'):
                            client_id = s['client_id']
                            path = s.get('current_path', '/')
                            short_id = client_id[:8]
                            options[f'session:{client_id}'] = f'Session {short_id}... ({path})'

                    self.tab_select.options = options
                    self.tab_select.update()

                    # Update status to show both counts
                    tab_count = len(self.tabs)
                    session_only_count = len([s for s in self.sessions if not s.get('tab_id')])
                    if tab_count > 0:
                        self.status_label.set_text(f'{tab_count} tab(s)')
                    else:
                        self.status_label.set_text(f'{len(self.sessions)} session(s)')

                    # Auto-select first option
                    if not self.selected_tab and options:
                        first_key = list(options.keys())[0]
                        self._select_item(first_key)
                    elif self.selected_tab:
                        # Update session ID for currently selected tab
                        self._update_session_for_selection()
                else:
                    self._show_disconnected()
        except Exception:
            self._show_disconnected()

    def _select_item(self, key: str) -> None:
        """Select a tab or session by key (format: 'tab:id' or 'session:id')."""
        self.selected_tab = key
        self.tab_select.value = key
        self._update_session_for_selection()
        self._refresh_panels()

    def _update_session_for_selection(self) -> None:
        """Update selected_session based on current selection."""
        if not self.selected_tab:
            self.selected_session = None
            return

        if self.selected_tab.startswith('tab:'):
            # It's a tab - find its current session
            tab_id = self.selected_tab[4:]  # Remove 'tab:' prefix
            for t in self.tabs:
                if t['tab_id'] == tab_id:
                    self.selected_session = t.get('current_session_id')
                    return
        elif self.selected_tab.startswith('session:'):
            # It's a direct session
            self.selected_session = self.selected_tab[8:]  # Remove 'session:' prefix
            return

        self.selected_session = None

    def _show_disconnected(self) -> None:
        """Show disconnected status."""
        self.status_indicator.classes(remove='text-gray-500 text-green-500')
        self.status_indicator.classes(add='text-red-500')
        self.status_label.set_text('Disconnected')

    def _on_tab_change(self, e: object) -> None:
        """Handle tab/session selection change."""
        key = e.value  # type: ignore
        self._select_item(key)
        if self.view_mode == 'screenshot':
            ui.timer(0.1, self._refresh_screen_capture, once=True)

    def _on_stance_executed(self, session_id: str) -> None:
        """Handle stance execution - auto capture screenshot."""
        # Update session and find corresponding tab
        self.selected_session = session_id

        # Find tab for this session, or use session directly
        for s in self.sessions:
            if s.get('client_id') == session_id:
                tab_id = s.get('tab_id')
                if tab_id:
                    self.selected_tab = f'tab:{tab_id}'
                else:
                    self.selected_tab = f'session:{session_id}'
                self.tab_select.value = self.selected_tab
                break

        ui.timer(0.3, self._refresh_screen_capture, once=True)

    async def _navigate_to_page(self, path: str) -> None:
        """Navigate to a page in the target app."""
        if self.view_mode == 'iframe':
            # Update iframe src
            url = f'{self.target_url}{path}'
            await ui.run_javascript(f'''
                const iframe = document.getElementById("target-iframe");
                if (iframe) iframe.src = "{url}";
            ''')
        else:
            # Navigate the target app's session via API
            if not self.selected_session:
                ui.notify('No session selected', type='warning')
                return

            try:
                async with httpx.AsyncClient(timeout=5.0) as client:
                    response = await client.get(
                        f'{self.api_base}/_insights/sessions/{self.selected_session}/navigate',
                        params={'path': path},
                    )
                    data = response.json()
                    if data.get('success'):
                        ui.notify(f'Navigated to {path}', type='positive')
                        # Wait for page load and capture screenshot
                        await asyncio.sleep(0.5)
                        await self._refresh_screen_capture()
                    else:
                        ui.notify(f'Navigation failed: {data.get("error")}', type='negative')
            except Exception as e:
                ui.notify(f'Navigation error: {e}', type='negative')

    def _refresh_panels(self) -> None:
        """Refresh all panels."""
        self._build_commands_panel.refresh()
        self._build_logs_panel.refresh()
        self._build_state_panel.refresh()
        self._build_hierarchy_panel.refresh()

    async def _refresh_all(self) -> None:
        """Refresh everything."""
        await self._refresh_sessions()
        self._refresh_panels()
        if self.view_mode == 'screenshot':
            await self._refresh_screen_capture()

    async def _setup_screen_capture(self) -> None:
        """Setup screen capture via the component."""
        if self._screen_capture:
            result = await self._screen_capture.setup_capture()
            if not result or not result.get('success'):
                error = result.get('error', 'Unknown error') if result else 'No response'
                self.capture_status.classes(remove='text-gray-500 text-green-500')
                self.capture_status.classes(add='text-red-500')
                ui.notify(f'Screen capture setup failed: {error}', type='negative')

    async def _capture_screenshot(self) -> None:
        """Capture screenshot from the component (for backward compatibility)."""
        await self._refresh_screen_capture()

    async def _fetch_viewport_dimensions(self) -> None:
        """Fetch viewport dimensions from target app for coordinate transformation."""
        if not self.selected_session:
            return

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{self.selected_session}/viewport'
                )
                if response.status_code == 200:
                    data = response.json()
                    self.viewport_width = data.get('width', 0)
                    self.viewport_height = data.get('height', 0)
        except Exception:
            pass

    async def _auto_refresh_screenshot(self) -> None:
        """Auto-refresh screenshot in screenshot mode."""
        if self.view_mode == 'screenshot' and self.screen_capture_active:
            await self._refresh_screen_capture()

    async def _refresh_pages(self) -> None:
        """Fetch registered pages from API."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f'{self.api_base}/_insights/pages')
                if response.status_code == 200:
                    data = response.json()
                    self.pages = data.get('pages', [])

                    # Update page selector
                    options = {p['path']: p['label'] for p in self.pages}
                    self.page_select.options = options
                    self.page_select.update()
        except Exception:
            pass

    async def _on_page_change(self, e: object) -> None:
        """Handle page selection change."""
        path = e.value  # type: ignore
        if path:
            await self._navigate_to_page(path)

    async def _check_console_logs(self) -> None:
        """Check for new console logs and show as notifications."""
        if not self.selected_session:
            return

        now = time.time()
        if now - self._last_notify_time < self._log_notify_rate:
            return  # Rate limit

        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{self.selected_session}/logs',
                    params={'limit': 10},
                )
                if response.status_code == 200:
                    data = response.json()
                    total = data.get('total', 0)

                    if total > self._last_log_count:
                        # New logs - show notification for latest
                        logs = data.get('logs', [])
                        if logs:
                            new_count = total - self._last_log_count
                            latest = logs[-1] if logs else None
                            if latest:
                                level = latest.get('level', 'log')
                                message = latest.get('message', '')[:100]
                                notify_type = {
                                    'error': 'negative',
                                    'warn': 'warning',
                                    'log': 'info',
                                }.get(level, 'info')

                                if new_count == 1:
                                    ui.notify(
                                        f'[{level}] {message}',
                                        type=notify_type,
                                        position='bottom-right',
                                        timeout=3000,
                                    )
                                else:
                                    ui.notify(
                                        f'{new_count} new console messages',
                                        type='info',
                                        position='bottom-right',
                                        timeout=2000,
                                    )

                                self._last_notify_time = now

                    self._last_log_count = total
        except Exception:
            pass

    async def _process_api_commands(self) -> None:
        """Process queued API commands in NiceGUI context."""
        from .api import process_command_queue_async
        await process_command_queue_async()
