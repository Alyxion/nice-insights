"""Demo app to test nice-insights functionality.

Run with:
    NICE_INSIGHTS_DEBUG=1 poetry run python examples/demo_app.py

Then in another terminal:
    poetry run python -m nice_insights.viewer
"""

from __future__ import annotations

import random
from datetime import datetime

from nicegui import ui, app

from nice_insights import command, stance, inject_insights, enable, register_pages

# Enable nice-insights (only active when NICE_INSIGHTS_DEBUG=1)
enable()

# Note: register_pages() is called at the bottom after class definitions


class DashboardPage:
    """Example dashboard page with commands and stances."""

    PAGE = {'path': '/', 'label': 'Dashboard'}

    def __init__(self) -> None:
        self.counter = 0
        self.items: list[dict] = []
        self.last_refresh: str = ''
        self.error_message: str | None = None
        self._generate_items()

    def _generate_items(self) -> None:
        """Generate random items."""
        self.items = [
            {
                'id': i,
                'name': f'Item {i}',
                'value': random.randint(1, 100),
                'status': random.choice(['active', 'pending', 'completed']),
            }
            for i in range(1, 6)
        ]
        self.last_refresh = datetime.now().strftime('%H:%M:%S')

    # ===== STANCES - Predefined states for MCP screenshots =====

    @stance(id='dashboard_default', description='Dashboard in default state')
    def stance_default(self) -> None:
        """Reset to default state."""
        self.counter = 0
        self.error_message = None
        self._generate_items()
        self._rebuild_ui()

    @stance(id='dashboard_high_counter', description='Dashboard with counter at 42')
    def stance_high_counter(self) -> None:
        """Set counter to 42 for testing."""
        self.counter = 42
        self.error_message = None
        self._rebuild_ui()

    @stance(id='dashboard_empty', description='Dashboard with no data items')
    def stance_empty(self) -> None:
        """Show empty state."""
        self.items = []
        self.error_message = None
        self._rebuild_ui()

    @stance(id='dashboard_error', description='Dashboard showing an error state')
    def stance_error(self) -> None:
        """Show error state."""
        self.error_message = 'Failed to load data from server!'
        self._rebuild_ui()

    @stance(id='dashboard_many_items', description='Dashboard with 20 items')
    def stance_many_items(self) -> None:
        """Show many items."""
        self.items = [
            {
                'id': i,
                'name': f'Item {i}',
                'value': random.randint(1, 100),
                'status': random.choice(['active', 'pending', 'completed']),
            }
            for i in range(1, 21)
        ]
        self.error_message = None
        self._rebuild_ui()

    # ===== COMMANDS =====

    @command(description='Increment the counter by 1')
    def increment(self) -> int:
        """Increment counter and return new value."""
        self.counter += 1
        self._update_counter_display()
        print(f'Counter incremented to {self.counter}')  # Will appear in console logs
        return self.counter

    @command(description='Reset counter to zero')
    def reset_counter(self) -> None:
        """Reset the counter."""
        self.counter = 0
        self._update_counter_display()
        print('Counter reset to 0')

    @command(description='Refresh the data table with new random values')
    def refresh_data(self) -> str:
        """Refresh the data with new random values."""
        self._generate_items()
        self.table.refresh()
        print(f'Data refreshed at {self.last_refresh}')
        return f'Refreshed at {self.last_refresh}'

    @command(description='Log a test message to console')
    def log_test(self) -> None:
        """Log various test messages."""
        print('This is a regular log message')
        console_log('This is console.log from Python')

    @command(description='Trigger an error in console')
    def trigger_error(self) -> None:
        """Log an error message."""
        console_error('This is a test error message!')

    def _update_counter_display(self) -> None:
        """Update the counter label."""
        if hasattr(self, 'counter_label'):
            self.counter_label.set_text(f'Counter: {self.counter}')

    def _rebuild_ui(self) -> None:
        """Rebuild UI components after state change."""
        self._update_counter_display()
        if hasattr(self, 'table'):
            self.table.refresh()
        if hasattr(self, 'error_container'):
            self.error_container.refresh()

    def build(self) -> None:
        """Build the dashboard UI."""
        with ui.column().classes('w-full max-w-4xl mx-auto p-4 gap-4'):
            # Header
            ui.label('Nice Insights Demo').classes('text-3xl font-bold')
            ui.label('Test the debugging features').classes('text-gray-500')

            ui.separator()

            # Counter section
            with ui.card().classes('w-full'):
                ui.label('Counter Demo').classes('text-xl font-semibold')
                with ui.row().classes('items-center gap-4'):
                    self.counter_label = ui.label(f'Counter: {self.counter}').classes(
                        'text-2xl font-mono'
                    )
                    ui.button('Increment', on_click=self.increment).props('color=primary')
                    ui.button('Reset', on_click=self.reset_counter).props('color=negative')

            # Error display (if any)
            @ui.refreshable
            def error_container() -> None:
                if self.error_message:
                    with ui.card().classes('w-full bg-red-100 border-red-500 border'):
                        with ui.row().classes('items-center gap-2'):
                            ui.icon('error', color='red').classes('text-2xl')
                            ui.label(self.error_message).classes('text-red-700 font-semibold')

            self.error_container = error_container
            error_container()

            # Data table section
            with ui.card().classes('w-full'):
                with ui.row().classes('w-full items-center justify-between'):
                    ui.label('Data Table').classes('text-xl font-semibold')
                    ui.label().bind_text_from(self, 'last_refresh', lambda x: f'Last refresh: {x}')
                    ui.button('Refresh', icon='refresh', on_click=self.refresh_data)

                @ui.refreshable
                def table() -> None:
                    if not self.items:
                        ui.label('No data available').classes('text-gray-500 italic py-4')
                    else:
                        columns = [
                            {'name': 'id', 'label': 'ID', 'field': 'id'},
                            {'name': 'name', 'label': 'Name', 'field': 'name'},
                            {'name': 'value', 'label': 'Value', 'field': 'value'},
                            {'name': 'status', 'label': 'Status', 'field': 'status'},
                        ]
                        ui.table(columns=columns, rows=self.items).classes('w-full')

                self.table = table
                table()

            # Console log section
            with ui.card().classes('w-full'):
                ui.label('Console Log Tests').classes('text-xl font-semibold')
                ui.label('Click buttons to generate console messages (visible in viewer)').classes(
                    'text-gray-500 text-sm'
                )
                with ui.row().classes('gap-2'):
                    ui.button('Log Info', on_click=lambda: console_log('Info message')).props(
                        'color=primary'
                    )
                    ui.button('Log Warning', on_click=lambda: console_warn('Warning message')).props(
                        'color=warning'
                    )
                    ui.button('Log Error', on_click=lambda: console_error('Error message')).props(
                        'color=negative'
                    )
                    ui.button(
                        'Log Object',
                        on_click=lambda: console_log({'user': 'test', 'count': self.counter}),
                    )

            # Navigation section
            with ui.card().classes('w-full'):
                ui.label('Navigation').classes('text-xl font-semibold')
                with ui.row().classes('gap-2'):
                    ui.link('Go to Settings', '/settings').classes(
                        'px-4 py-2 bg-blue-500 text-white rounded'
                    )
                    ui.link('Go to About', '/about').classes(
                        'px-4 py-2 bg-green-500 text-white rounded'
                    )

        # Inject insights component
        inject_insights(self)


class SettingsPage:
    """Example settings page with stances."""

    PAGE = {'path': '/settings', 'label': 'Settings'}

    def __init__(self) -> None:
        self.dark_mode = False
        self.notifications = True
        self.volume = 50

    # ===== STANCES =====

    @stance(id='settings_default', description='Settings with default values')
    def stance_default(self) -> None:
        """Reset to defaults."""
        self.dark_mode = False
        self.notifications = True
        self.volume = 50

    @stance(id='settings_dark_mode', description='Settings with dark mode enabled')
    def stance_dark_mode(self) -> None:
        """Enable dark mode."""
        self.dark_mode = True

    @stance(id='settings_all_off', description='Settings with everything disabled')
    def stance_all_off(self) -> None:
        """Disable all settings."""
        self.dark_mode = False
        self.notifications = False
        self.volume = 0

    # ===== COMMANDS =====

    @command(description='Toggle dark mode')
    def toggle_dark(self) -> bool:
        """Toggle dark mode setting."""
        self.dark_mode = not self.dark_mode
        print(f'Dark mode: {self.dark_mode}')
        return self.dark_mode

    @command(description='Reset all settings to defaults')
    def reset_settings(self) -> None:
        """Reset settings to defaults."""
        self.dark_mode = False
        self.notifications = True
        self.volume = 50
        print('Settings reset to defaults')

    def build(self) -> None:
        """Build the settings UI."""
        with ui.column().classes('w-full max-w-2xl mx-auto p-4 gap-4'):
            ui.label('Settings').classes('text-3xl font-bold')

            ui.link('Back to Dashboard', '/').classes('text-blue-500')

            ui.separator()

            with ui.card().classes('w-full'):
                ui.label('Preferences').classes('text-xl font-semibold mb-4')

                ui.switch('Dark Mode').bind_value(self, 'dark_mode')
                ui.switch('Notifications').bind_value(self, 'notifications')

                ui.label(f'Volume: {self.volume}%')
                ui.slider(min=0, max=100).bind_value(self, 'volume')

        inject_insights(self)


class AboutPage:
    """Example about page."""

    PAGE = {'path': '/about', 'label': 'About'}

    def __init__(self) -> None:
        self.version = '1.0.0'
        self.build_date = '2024-01-15'

    @command(description='Show version info in console')
    def show_version(self) -> dict:
        """Show version information."""
        info = {'version': self.version, 'build_date': self.build_date}
        print(f'Version info: {info}')
        return info

    def build(self) -> None:
        """Build the about UI."""
        with ui.column().classes('w-full max-w-2xl mx-auto p-4 gap-4'):
            ui.label('About').classes('text-3xl font-bold')

            ui.link('Back to Dashboard', '/').classes('text-blue-500')

            ui.separator()

            with ui.card().classes('w-full'):
                ui.label('Nice Insights Demo App').classes('text-xl font-semibold')
                ui.label(f'Version: {self.version}')
                ui.label(f'Build Date: {self.build_date}')
                ui.label('A demo application to test nice-insights debugging features.')

        inject_insights(self)


# Helper functions for console logging
def console_log(message: object) -> None:
    """Log a message to the browser console."""
    ui.run_javascript(f'console.log({_js_repr(message)})')


def console_warn(message: object) -> None:
    """Log a warning to the browser console."""
    ui.run_javascript(f'console.warn({_js_repr(message)})')


def console_error(message: object) -> None:
    """Log an error to the browser console."""
    ui.run_javascript(f'console.error({_js_repr(message)})')


def _js_repr(value: object) -> str:
    """Convert a Python value to JavaScript representation."""
    import json
    if isinstance(value, str):
        return json.dumps(value)
    try:
        return json.dumps(value)
    except (TypeError, ValueError):
        return json.dumps(str(value))


# Page routes
@ui.page('/')
def index() -> None:
    """Dashboard page."""
    page = DashboardPage()
    page.build()


@ui.page('/settings')
def settings() -> None:
    """Settings page."""
    page = SettingsPage()
    page.build()


@ui.page('/about')
def about() -> None:
    """About page."""
    page = AboutPage()
    page.build()


if __name__ in {'__main__', '__mp_main__'}:
    # Register all pages upfront so they appear in the insights viewer
    register_pages(DashboardPage, SettingsPage, AboutPage)

    print('Starting demo app...')
    print('Make sure to set NICE_INSIGHTS_DEBUG=1 to enable debugging')
    print('Open http://localhost:8080 in your browser')
    ui.run(port=8080, title='Nice Insights Demo', reload=True, show=False)
