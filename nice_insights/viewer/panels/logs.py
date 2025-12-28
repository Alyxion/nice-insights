"""Console logs panel for viewing browser console output."""

from __future__ import annotations

from typing import Callable

import httpx
from nicegui import ui


class LogsPanel:
    """Panel for viewing browser console logs."""

    def __init__(
        self,
        api_base: str,
        get_session: Callable[[], str | None],
    ) -> None:
        """Initialize the logs panel.

        Args:
            api_base: Base URL for the insights API
            get_session: Callable that returns the current session ID
        """
        self.api_base = api_base
        self.get_session = get_session
        self.logs: list[dict] = []
        self.level_filter: str | None = None
        self.auto_refresh = True

    def build(self) -> None:
        """Build the logs panel UI."""
        session_id = self.get_session()

        if not session_id:
            ui.label('No session selected').classes('text-gray-500 italic')
            return

        with ui.column().classes('w-full h-full gap-2'):
            # Header with controls
            with ui.row().classes('w-full items-center gap-2'):
                ui.label('Console Logs').classes('text-lg font-semibold')
                ui.space()

                # Level filter
                ui.select(
                    options={
                        None: 'All',
                        'log': 'Log',
                        'info': 'Info',
                        'warn': 'Warn',
                        'error': 'Error',
                    },
                    value=self.level_filter,
                    on_change=lambda e: self._set_filter(e.value),
                ).classes('w-24').props('dense')

                # Auto-refresh toggle
                self.auto_refresh_switch = ui.switch(
                    'Auto',
                    value=self.auto_refresh,
                    on_change=lambda e: self._toggle_auto_refresh(e.value),
                )

                # Refresh button
                ui.button(
                    icon='refresh',
                    on_click=self._load_logs,
                ).props('flat dense')

                # Clear button
                ui.button(
                    icon='delete',
                    on_click=self._clear_logs,
                ).props('flat dense color=negative')

            # Logs container with scroll
            with ui.scroll_area().classes('w-full flex-grow'):
                self.logs_container = ui.column().classes('w-full gap-1')

            # Load initial logs
            ui.timer(0.1, self._load_logs, once=True)

            # Auto-refresh timer
            self._refresh_timer = ui.timer(2.0, self._auto_load_logs)

    def _set_filter(self, level: str | None) -> None:
        """Set the log level filter."""
        self.level_filter = level
        ui.timer(0.1, self._load_logs, once=True)

    def _toggle_auto_refresh(self, enabled: bool) -> None:
        """Toggle auto-refresh."""
        self.auto_refresh = enabled
        if hasattr(self, '_refresh_timer'):
            self._refresh_timer.active = enabled

    async def _auto_load_logs(self) -> None:
        """Auto-load logs if enabled."""
        if self.auto_refresh:
            await self._load_logs()

    async def _load_logs(self) -> None:
        """Load logs from the API."""
        session_id = self.get_session()
        if not session_id:
            return

        try:
            params = {'limit': 200}
            if self.level_filter:
                params['level'] = self.level_filter

            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{session_id}/logs',
                    params=params,
                )
                if response.status_code == 200:
                    data = response.json()
                    new_logs = data.get('logs', [])

                    # Only update if logs changed
                    if new_logs != self.logs:
                        self.logs = new_logs
                        self._render_logs()
        except Exception:
            pass  # Silently fail for auto-refresh

    def _render_logs(self) -> None:
        """Render the log entries."""
        self.logs_container.clear()

        if not self.logs:
            with self.logs_container:
                ui.label('No logs').classes('text-gray-500 italic')
            return

        with self.logs_container:
            for log in reversed(self.logs):  # Newest first
                self._render_log_entry(log)

    def _render_log_entry(self, log: dict) -> None:
        """Render a single log entry."""
        level = log.get('level', 'log')
        message = log.get('message', '')
        timestamp = log.get('timestamp', '')

        # Color based on level
        level_colors = {
            'log': 'text-gray-700',
            'info': 'text-blue-600',
            'warn': 'text-yellow-600',
            'error': 'text-red-600',
            'debug': 'text-gray-500',
        }
        color = level_colors.get(level, 'text-gray-700')

        # Level badges
        level_badges = {
            'log': 'bg-gray-200',
            'info': 'bg-blue-100',
            'warn': 'bg-yellow-100',
            'error': 'bg-red-100',
            'debug': 'bg-gray-100',
        }
        badge = level_badges.get(level, 'bg-gray-200')

        with ui.row().classes('w-full items-start gap-2 py-1 border-b'):
            # Time
            if timestamp:
                time_str = timestamp.split('T')[1][:8] if 'T' in timestamp else timestamp
                ui.label(time_str).classes('text-xs text-gray-400 w-16')

            # Level badge
            ui.label(level.upper()).classes(
                f'text-xs px-1 rounded {badge} w-12 text-center'
            )

            # Message
            ui.label(message).classes(f'flex-grow text-sm {color} break-all')

    async def _clear_logs(self) -> None:
        """Clear logs for the current session."""
        session_id = self.get_session()
        if not session_id:
            return

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.delete(
                    f'{self.api_base}/_insights/sessions/{session_id}/logs'
                )
                if response.status_code == 200:
                    self.logs = []
                    self._render_logs()
                    ui.notify('Logs cleared', type='positive')
        except Exception as e:
            ui.notify(f'Failed to clear logs: {e}', type='negative')
