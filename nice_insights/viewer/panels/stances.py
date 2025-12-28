"""Stances panel for executing predefined page states."""

from __future__ import annotations

from typing import Callable

import httpx
from nicegui import ui


class StancesPanel:
    """Panel for viewing and executing stances."""

    def __init__(
        self,
        api_base: str,
        get_session: Callable[[], str | None],
        on_stance_executed: Callable[[str], None] | None = None,
    ) -> None:
        """Initialize the stances panel.

        Args:
            api_base: Base URL for the insights API
            get_session: Callable that returns the current session ID
            on_stance_executed: Callback when a stance is executed (receives session_id)
        """
        self.api_base = api_base
        self.get_session = get_session
        self.on_stance_executed = on_stance_executed
        self.stances: list[dict] = []

    def build(self) -> None:
        """Build the stances panel UI."""
        with ui.column().classes('w-full gap-2'):
            ui.label('Stances').classes('text-lg font-semibold')
            ui.label('Click to set app state').classes('text-xs text-gray-500')

            self.stances_container = ui.column().classes('w-full gap-1')

            # Load stances initially and refresh periodically
            ui.timer(0.1, self._load_stances, once=True)
            ui.timer(2.0, self._load_stances)  # Refresh every 2 seconds

    async def _load_stances(self) -> None:
        """Load available stances from API."""
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                response = await client.get(f'{self.api_base}/_insights/stances')
                if response.status_code == 200:
                    data = response.json()
                    new_stances = data.get('stances', [])
                    # Only re-render if stances changed
                    new_ids = {s['id'] for s in new_stances}
                    old_ids = {s['id'] for s in self.stances}
                    if new_ids != old_ids:
                        self.stances = new_stances
                        self._render_stances()
                    elif not self.stances and not new_stances:
                        # Still empty, make sure UI shows that
                        self._render_stances()
        except Exception:
            pass  # Silently ignore refresh errors

    def _render_stances(self) -> None:
        """Render the stance buttons."""
        self.stances_container.clear()

        if not self.stances:
            with self.stances_container:
                ui.label('No stances defined').classes('text-gray-500 italic text-sm')
            return

        with self.stances_container:
            for stance in self.stances:
                self._create_stance_button(stance)

    def _create_stance_button(self, stance: dict) -> None:
        """Create a button for a single stance."""
        with ui.card().classes('w-full p-2 cursor-pointer hover:bg-gray-700').on(
            'click', lambda s=stance: self._execute_stance(s['id'])
        ):
            with ui.column().classes('gap-0'):
                with ui.row().classes('items-center gap-2'):
                    ui.icon('play_circle', size='sm').classes('text-green-400')
                    ui.label(stance['id']).classes('font-medium text-sm')
                if stance.get('description'):
                    ui.label(stance['description']).classes('text-xs text-gray-400')
                ui.label(f"Page: {stance.get('page_class', 'Unknown')}").classes(
                    'text-xs text-gray-500'
                )

    async def _execute_stance(self, stance_id: str) -> None:
        """Execute a stance."""
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/stances/{stance_id}/execute',
                    params={'wait': 0.5},
                )
                data = response.json()

                if data.get('success'):
                    ui.notify(f'Stance "{stance_id}" executed', type='positive')
                    # Notify callback with session ID for screenshot
                    if self.on_stance_executed and data.get('session_id'):
                        self.on_stance_executed(data['session_id'])
                else:
                    ui.notify(
                        f'Stance failed: {data.get("error")}',
                        type='negative',
                    )
        except Exception as e:
            ui.notify(f'Error: {e}', type='negative')
