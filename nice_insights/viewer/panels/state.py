"""State inspector panel for viewing page state."""

from __future__ import annotations

from typing import Callable

import httpx
from nicegui import ui


class StatePanel:
    """Panel for inspecting page instance state using JSON tree view."""

    def __init__(
        self,
        api_base: str,
        get_session: Callable[[], str | None],
    ) -> None:
        """Initialize the state panel.

        Args:
            api_base: Base URL for the insights API
            get_session: Callable that returns the current session ID
        """
        self.api_base = api_base
        self.get_session = get_session
        self.state: dict = {}
        self.current_path: str = ''

    def build(self) -> None:
        """Build the state panel UI."""
        session_id = self.get_session()

        if not session_id:
            ui.label('No session selected').classes('text-gray-500 italic')
            return

        with ui.column().classes('w-full gap-2'):
            # Header
            with ui.row().classes('w-full items-center gap-2'):
                ui.label('App State').classes('text-lg font-semibold')
                self.path_label = ui.label().classes('text-sm text-gray-500')
                ui.space()
                ui.button(
                    icon='refresh',
                    on_click=self._load_state,
                ).props('flat dense')

            # JSON tree container
            self.tree_container = ui.column().classes('w-full')

            # Load initial state
            ui.timer(0.1, self._load_state, once=True)
            ui.timer(3.0, self._load_state)

    async def _load_state(self) -> None:
        """Load state from the API."""
        session_id = self.get_session()
        if not session_id:
            return

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{session_id}/state'
                )
                if response.status_code == 200:
                    data = response.json()
                    new_state = data.get('state', {})
                    new_path = data.get('path', '')

                    if new_path != self.current_path:
                        self.current_path = new_path
                        self.path_label.set_text(f'Path: {new_path}')

                    if new_state != self.state:
                        self.state = new_state
                        self._render_state()
        except Exception:
            pass

    def _render_state(self) -> None:
        """Render the state as expandable JSON tree."""
        self.tree_container.clear()

        if not self.state:
            with self.tree_container:
                ui.label('No state available').classes('text-gray-500 italic')
            return

        with self.tree_container:
            # Use NiceGUI's tree component with JSON data
            tree_data = self._build_tree_nodes(self.state)
            tree = ui.tree(
                tree_data,
                label_key='label',
                children_key='children',
            ).props('dense').classes('w-full')
            tree.expand()

    def _build_tree_nodes(
        self,
        data: dict | list | object,
        parent_key: str = '',
    ) -> list[dict]:
        """Build tree node structure from data."""
        nodes = []

        if isinstance(data, dict):
            for key, value in sorted(data.items()):
                node = self._create_node(key, value)
                nodes.append(node)
        elif isinstance(data, list):
            for i, item in enumerate(data):
                node = self._create_node(f'[{i}]', item)
                nodes.append(node)

        return nodes

    def _create_node(self, key: str, value: object) -> dict:
        """Create a tree node for a key-value pair."""
        node_id = f'{key}_{id(value)}'

        if isinstance(value, dict):
            return {
                'id': node_id,
                'label': f'{key}: {{...}}',
                'icon': 'data_object',
                'children': self._build_tree_nodes(value),
            }
        elif isinstance(value, list):
            return {
                'id': node_id,
                'label': f'{key}: [{len(value)} items]',
                'icon': 'list',
                'children': self._build_tree_nodes(value),
            }
        else:
            formatted = self._format_value(value)
            return {
                'id': node_id,
                'label': f'{key}: {formatted}',
                'icon': self._get_type_icon(value),
            }

    def _format_value(self, value: object) -> str:
        """Format a value for display."""
        if value is None:
            return 'null'
        if isinstance(value, bool):
            return 'true' if value else 'false'
        if isinstance(value, str):
            if len(value) > 50:
                return f'"{value[:50]}..."'
            return f'"{value}"'
        if isinstance(value, (int, float)):
            return str(value)
        return str(value)

    def _get_type_icon(self, value: object) -> str:
        """Get icon for value type."""
        if value is None:
            return 'block'
        if isinstance(value, bool):
            return 'toggle_on' if value else 'toggle_off'
        if isinstance(value, str):
            return 'text_fields'
        if isinstance(value, (int, float)):
            return 'tag'
        return 'help'
