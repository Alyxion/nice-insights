"""Pages panel for viewing registered pages."""

from __future__ import annotations

from typing import Callable

import httpx
from nicegui import ui


class PagesPanel:
    """Panel for viewing registered pages and navigation."""

    def __init__(
        self,
        api_base: str,
        target_url: str,
        on_navigate: Callable[[str], None] | None = None,
    ) -> None:
        """Initialize the pages panel.

        Args:
            api_base: Base URL for the insights API
            target_url: Base URL of the target app
            on_navigate: Callback when navigating to a page (receives path)
        """
        self.api_base = api_base
        self.target_url = target_url
        self.on_navigate = on_navigate
        self.pages: list[dict] = []

    def build(self) -> None:
        """Build the pages panel UI."""
        with ui.column().classes('w-full gap-2'):
            ui.label('Pages').classes('text-lg font-semibold')
            ui.label('Click to navigate').classes('text-xs text-gray-500')

            self.pages_container = ui.column().classes('w-full gap-1')

            # Load pages
            ui.timer(0.1, self._load_pages, once=True)

    async def _load_pages(self) -> None:
        """Load registered pages from API."""
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                response = await client.get(f'{self.api_base}/_insights/pages')
                if response.status_code == 200:
                    data = response.json()
                    self.pages = data.get('pages', [])
                    self._render_pages()
                else:
                    with self.pages_container:
                        ui.label('Failed to load pages').classes('text-red-500 text-sm')
        except Exception as e:
            with self.pages_container:
                ui.label(f'Error: {e}').classes('text-red-500 text-sm')

    def _render_pages(self) -> None:
        """Render the page list."""
        self.pages_container.clear()

        if not self.pages:
            with self.pages_container:
                ui.label('No pages registered').classes('text-gray-500 italic text-sm')
            return

        with self.pages_container:
            for page in self.pages:
                self._create_page_item(page)

    def _create_page_item(self, page: dict) -> None:
        """Create an item for a single page."""
        path = page.get('path', '/')
        label = page.get('label', path)
        class_name = page.get('class_name', 'Unknown')
        commands = page.get('commands', [])

        with ui.card().classes('w-full p-2 cursor-pointer hover:bg-gray-700').on(
            'click', lambda p=path: self._navigate_to(p)
        ):
            with ui.column().classes('gap-0'):
                with ui.row().classes('items-center gap-2'):
                    ui.icon('description', size='sm').classes('text-blue-400')
                    ui.label(label).classes('font-medium text-sm')
                ui.label(path).classes('text-xs text-gray-400 font-mono')
                ui.label(f'Class: {class_name}').classes('text-xs text-gray-500')
                if commands:
                    ui.label(f'{len(commands)} command(s)').classes(
                        'text-xs text-green-400'
                    )

    def _navigate_to(self, path: str) -> None:
        """Navigate to a page path."""
        if self.on_navigate:
            self.on_navigate(path)
        ui.notify(f'Navigating to {path}', type='info')
