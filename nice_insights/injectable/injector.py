"""Helper functions for injecting InsightsComponent into pages."""

from __future__ import annotations

from typing import TYPE_CHECKING

from ..core.config import is_enabled

if TYPE_CHECKING:
    from .component import InsightsComponent


def inject_insights(page_instance: object | None = None) -> InsightsComponent | None:
    """Inject InsightsComponent into the current page context.

    Call this at the end of your page's build() method:

        class MyPage:
            PAGE = {'path': '/', 'label': 'My Page'}  # Optional: auto-registers page

            def build(self):
                ui.label('Hello')
                inject_insights(self)

    This is a no-op when NICE_INSIGHTS_DEBUG is not set, so it's safe
    to leave in production code.

    Args:
        page_instance: The page class instance to attach commands from.
            If provided, commands decorated with @command will be
            discoverable and executable via the API. If the class has
            a PAGE attribute with 'path' and optionally 'label', the
            page will be auto-registered in the insights registry.

    Returns:
        InsightsComponent instance if insights is enabled, None otherwise.
    """
    if not is_enabled():
        return None

    # Auto-register page if it has PAGE metadata
    if page_instance:
        page_class = type(page_instance)
        page_meta = getattr(page_class, 'PAGE', None)
        if page_meta and isinstance(page_meta, dict) and 'path' in page_meta:
            from ..core.registry import InsightsRegistry
            from ..core.decorators import discover_commands_on_instance

            registry = InsightsRegistry()
            path = page_meta['path']
            label = page_meta.get('label', page_class.__name__)

            # Discover commands from the instance
            commands = discover_commands_on_instance(page_instance)

            # Register the page
            registry.register_page(
                path=path,
                page_class=page_class,
                label=label,
                commands=commands,
            )

    from .component import InsightsComponent
    return InsightsComponent(page_instance=page_instance)


def register_pages(*page_classes: type) -> None:
    """Register page classes for insights discovery.

    Call this at app startup to make all pages visible in the insights
    viewer before they are visited:

        from nice_insights import register_pages

        register_pages(DashboardPage, SettingsPage, AboutPage)

    Each page class should have a PAGE attribute:

        class DashboardPage:
            PAGE = {'path': '/', 'label': 'Dashboard'}

    Args:
        *page_classes: Page classes to register
    """
    if not is_enabled():
        return

    from ..core.registry import InsightsRegistry
    from ..core.decorators import discover_commands_on_class

    registry = InsightsRegistry()

    for page_class in page_classes:
        page_meta = getattr(page_class, 'PAGE', None)
        if page_meta and isinstance(page_meta, dict) and 'path' in page_meta:
            path = page_meta['path']
            label = page_meta.get('label', page_class.__name__)

            # Discover commands from the class (not instance)
            commands = discover_commands_on_class(page_class)

            registry.register_page(
                path=path,
                page_class=page_class,
                label=label,
                commands=commands,
            )


def auto_inject() -> None:
    """Auto-inject insights into all pages via app.on_connect.

    Call this once at app startup to automatically inject the
    InsightsComponent into every page without manual injection.

    This is less flexible than manual injection since it can't
    associate page instances with commands, but it's useful for
    basic console log capture and screenshots.

    Example:
        from nice_insights import auto_inject

        if __name__ == '__main__':
            auto_inject()
            ui.run()
    """
    if not is_enabled():
        return

    from nicegui import app, background_tasks
    from .component import InsightsComponent

    @app.on_connect
    async def _on_connect() -> None:
        """Inject component after connection is established."""
        import asyncio

        async def delayed_inject() -> None:
            # Small delay to ensure page is built
            await asyncio.sleep(0.1)
            InsightsComponent()

        background_tasks.create(delayed_inject())
