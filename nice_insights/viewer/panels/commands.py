"""Commands panel for executing page commands."""

from __future__ import annotations

from typing import Callable

import httpx
from nicegui import ui


class CommandsPanel:
    """Panel for viewing and executing page commands."""

    def __init__(
        self,
        api_base: str,
        get_session: Callable[[], str | None],
    ) -> None:
        """Initialize the commands panel.

        Args:
            api_base: Base URL for the insights API
            get_session: Callable that returns the current session ID
        """
        self.api_base = api_base
        self.get_session = get_session
        self.commands: list[dict] = []

    def build(self) -> None:
        """Build the commands panel UI."""
        session_id = self.get_session()

        if not session_id:
            ui.label('No session selected').classes('text-gray-500 italic')
            return

        with ui.column().classes('w-full gap-2'):
            ui.label('Commands').classes('text-lg font-semibold')

            # Command list container
            self.commands_container = ui.column().classes('w-full gap-1')

            # Load commands
            ui.timer(0.1, self._load_commands, once=True)

    async def _load_commands(self) -> None:
        """Load commands for the current session."""
        session_id = self.get_session()
        if not session_id:
            return

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{session_id}'
                )
                if response.status_code == 200:
                    data = response.json()
                    self.commands = data.get('commands', [])
                    self._render_commands()
                else:
                    with self.commands_container:
                        ui.label('Failed to load commands').classes('text-red-500')
        except Exception as e:
            with self.commands_container:
                ui.label(f'Error: {e}').classes('text-red-500')

    def _render_commands(self) -> None:
        """Render the command buttons."""
        self.commands_container.clear()

        if not self.commands:
            with self.commands_container:
                ui.label('No commands available').classes('text-gray-500 italic')
            return

        with self.commands_container:
            for cmd in self.commands:
                self._create_command_button(cmd)

    def _create_command_button(self, cmd: dict) -> None:
        """Create a button for a single command."""
        with ui.card().classes('w-full p-2'):
            with ui.row().classes('w-full items-center justify-between'):
                with ui.column().classes('gap-0'):
                    ui.label(cmd['name']).classes('font-medium')
                    if cmd.get('description'):
                        ui.label(cmd['description']).classes(
                            'text-xs text-gray-500'
                        )

                ui.button(
                    'Run',
                    on_click=lambda c=cmd: self._execute_command(c['name']),
                ).props('dense')

    async def _execute_command(self, command_name: str) -> None:
        """Execute a command on the current session."""
        session_id = self.get_session()
        if not session_id:
            ui.notify('No session selected', type='warning')
            return

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                response = await client.post(
                    f'{self.api_base}/_insights/sessions/{session_id}/command',
                    json={'command_name': command_name, 'args': {}},
                )
                data = response.json()

                if data.get('success'):
                    result = data.get('result', {}).get('value')
                    ui.notify(f'Command executed: {result}', type='positive')
                else:
                    ui.notify(
                        f'Command failed: {data.get("error")}',
                        type='negative',
                    )
        except Exception as e:
            ui.notify(f'Error: {e}', type='negative')
