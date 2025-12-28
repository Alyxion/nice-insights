"""Hierarchy panel for viewing NiceGUI element tree."""

from __future__ import annotations

from typing import Callable

import httpx
from nicegui import ui


class HierarchyPanel:
    """Panel for viewing the NiceGUI element hierarchy."""

    def __init__(
        self,
        api_base: str,
        get_session: Callable[[], str | None],
    ) -> None:
        """Initialize the hierarchy panel.

        Args:
            api_base: Base URL for the insights API
            get_session: Callable that returns the current session ID
        """
        self.api_base = api_base
        self.get_session = get_session
        self.hierarchy: dict = {}

    def build(self) -> None:
        """Build the hierarchy panel UI."""
        session_id = self.get_session()

        if not session_id:
            ui.label('No session selected').classes('text-gray-500 italic text-sm')
            return

        with ui.column().classes('w-full gap-2'):
            with ui.row().classes('items-center gap-2'):
                ui.label('Element Tree').classes('text-lg font-semibold')
                ui.button(icon='refresh', on_click=self._refresh).props(
                    'flat dense round size=sm'
                )

            self.tree_container = ui.column().classes('w-full')

            # Load hierarchy
            ui.timer(0.1, self._load_hierarchy, once=True)

    async def _refresh(self) -> None:
        """Refresh the hierarchy."""
        await self._load_hierarchy()

    async def _load_hierarchy(self) -> None:
        """Load element hierarchy from API."""
        session_id = self.get_session()
        if not session_id:
            return

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(
                    f'{self.api_base}/_insights/sessions/{session_id}/hierarchy'
                )
                if response.status_code == 200:
                    self.hierarchy = response.json()
                    self._render_tree()
                else:
                    self.tree_container.clear()
                    with self.tree_container:
                        ui.label('Failed to load hierarchy').classes('text-red-500 text-sm')
        except Exception as e:
            self.tree_container.clear()
            with self.tree_container:
                ui.label(f'Error: {e}').classes('text-red-500 text-sm')

    def _render_tree(self) -> None:
        """Render the element tree."""
        self.tree_container.clear()

        root_elements = self.hierarchy.get('root_elements', [])

        if not root_elements:
            with self.tree_container:
                ui.label('No elements found').classes('text-gray-500 italic text-sm')
            return

        with self.tree_container:
            for element in root_elements:
                self._render_node(element, depth=0)

    def _render_node(self, node: dict, depth: int) -> None:
        """Render a single node and its children."""
        element_type = node.get('type', 'unknown')
        element_id = node.get('id', '')
        classes = node.get('classes', '')
        text = node.get('text', '')
        props = node.get('props', {})
        children = node.get('children', [])

        # Indent based on depth
        indent = depth * 16

        with ui.expansion(
            text=f'{element_type}',
            icon=self._get_icon_for_type(element_type),
            value=depth < 2,  # Expand first 2 levels by default
        ).classes(f'w-full').style(f'margin-left: {indent}px'):
            with ui.column().classes('gap-1 pl-4'):
                # Element ID
                ui.label(f'ID: {element_id}').classes('text-xs text-gray-500 font-mono')

                # Classes if any
                if classes:
                    ui.label(f'Classes: {classes}').classes('text-xs text-blue-400')

                # Text content if any
                if text:
                    display_text = text[:50] + '...' if len(text) > 50 else text
                    ui.label(f'Text: "{display_text}"').classes('text-xs text-green-400')

                # Props if any
                if props:
                    props_str = ', '.join(f'{k}={v}' for k, v in props.items())
                    ui.label(f'Props: {props_str}').classes('text-xs text-yellow-400')

                # Render children
                if children:
                    ui.label(f'{len(children)} children').classes('text-xs text-gray-400')
                    for child in children:
                        self._render_node(child, depth + 1)

    def _get_icon_for_type(self, element_type: str) -> str:
        """Get an icon name for an element type."""
        icon_map = {
            'column': 'view_column',
            'row': 'view_stream',
            'card': 'credit_card',
            'label': 'text_fields',
            'button': 'smart_button',
            'input': 'input',
            'table': 'table_chart',
            'image': 'image',
            'icon': 'emoji_symbols',
            'link': 'link',
            'header': 'vertical_align_top',
            'footer': 'vertical_align_bottom',
            'drawer': 'menu',
            'tabs': 'tab',
            'dialog': 'open_in_new',
            'menu': 'menu',
            'separator': 'horizontal_rule',
            'space': 'space_bar',
            'splitter': 'vertical_split',
            'scroll_area': 'unfold_more',
            'expansion': 'expand_more',
        }
        return icon_map.get(element_type, 'widgets')
