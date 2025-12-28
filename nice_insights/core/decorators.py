"""Decorators for defining commands on page classes."""

from __future__ import annotations

from functools import wraps
from typing import Any, Callable, TypeVar

T = TypeVar('T')


def command(
    name: str | None = None,
    description: str = '',
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator to mark a method as an executable command.

    Usage:
        class MyPage:
            @command(description='Refresh the dashboard data')
            def refresh_data(self):
                ...

            @command(name='reset', description='Reset to defaults')
            def reset_view(self):
                ...

    Args:
        name: Command name (defaults to method name)
        description: Human-readable description of the command

    Returns:
        Decorated method with command metadata attached
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        func._insights_command = True  # type: ignore
        func._insights_command_name = name or func.__name__  # type: ignore
        func._insights_command_description = description  # type: ignore

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            return func(*args, **kwargs)

        # Copy attributes to wrapper
        wrapper._insights_command = True  # type: ignore
        wrapper._insights_command_name = name or func.__name__  # type: ignore
        wrapper._insights_command_description = description  # type: ignore

        return wrapper

    return decorator


def discover_commands_on_class(page_class: type) -> dict[str, dict[str, Any]]:
    """Discover all @command decorated methods on a page class.

    Args:
        page_class: The page class to inspect

    Returns:
        Dict mapping command names to their metadata:
        {
            'command_name': {
                'method_name': 'actual_method_name',
                'description': 'Command description',
                'method': <bound method>,
            }
        }
    """
    commands: dict[str, dict[str, Any]] = {}

    for attr_name in dir(page_class):
        if attr_name.startswith('_'):
            continue

        attr = getattr(page_class, attr_name, None)
        if callable(attr) and getattr(attr, '_insights_command', False):
            cmd_name = getattr(attr, '_insights_command_name', attr_name)
            cmd_desc = getattr(attr, '_insights_command_description', '')

            commands[cmd_name] = {
                'method_name': attr_name,
                'description': cmd_desc,
                'method': attr,
            }

    return commands


def discover_commands_on_instance(instance: object) -> dict[str, dict[str, Any]]:
    """Discover all @command decorated methods on a page instance.

    Similar to discover_commands but works on instances, returning
    bound methods that can be called directly.

    Args:
        instance: The page instance to inspect

    Returns:
        Dict mapping command names to their metadata with bound methods
    """
    commands: dict[str, dict[str, Any]] = {}

    for attr_name in dir(instance):
        if attr_name.startswith('_'):
            continue

        attr = getattr(instance, attr_name, None)
        if callable(attr) and getattr(attr, '_insights_command', False):
            cmd_name = getattr(attr, '_insights_command_name', attr_name)
            cmd_desc = getattr(attr, '_insights_command_description', '')

            commands[cmd_name] = {
                'method_name': attr_name,
                'description': cmd_desc,
                'method': attr,  # Bound method
            }

    return commands


def stance(
    id: str,
    description: str = '',
    path: str | None = None,
) -> Callable[[Callable[..., T]], Callable[..., T]]:
    """Decorator to define a stance (predefined page state) for testing.

    A stance sets up the page in a specific state for screenshot capture.
    Stances are discoverable by the MCP and can be executed remotely.

    Usage:
        class DashboardPage:
            PAGE = {'path': '/dashboard', 'label': 'Dashboard'}

            @stance(id='dashboard_empty', description='Dashboard with no data')
            def setup_empty(self):
                self.items = []
                self.show_empty_state = True

            @stance(id='dashboard_error', description='Dashboard showing error')
            def setup_error(self):
                self.error_message = 'Failed to load data'
                self.show_error = True

    Args:
        id: Unique identifier for the stance (used by MCP)
        description: Human-readable description of what state this creates
        path: Optional path override (defaults to page's PATH)

    Returns:
        Decorated method with stance metadata attached
    """
    def decorator(func: Callable[..., T]) -> Callable[..., T]:
        func._insights_stance = True  # type: ignore
        func._insights_stance_id = id  # type: ignore
        func._insights_stance_description = description  # type: ignore
        func._insights_stance_path = path  # type: ignore

        @wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> T:
            return func(*args, **kwargs)

        # Copy attributes to wrapper
        wrapper._insights_stance = True  # type: ignore
        wrapper._insights_stance_id = id  # type: ignore
        wrapper._insights_stance_description = description  # type: ignore
        wrapper._insights_stance_path = path  # type: ignore

        return wrapper

    return decorator


def discover_stances(page_class: type) -> dict[str, dict[str, Any]]:
    """Discover all @stance decorated methods on a page class.

    Args:
        page_class: The page class to inspect

    Returns:
        Dict mapping stance IDs to their metadata
    """
    stances: dict[str, dict[str, Any]] = {}

    # Get page path from PAGE dict if available
    page_info = getattr(page_class, 'PAGE', {})
    default_path = page_info.get('path', '/')

    for attr_name in dir(page_class):
        if attr_name.startswith('_'):
            continue

        attr = getattr(page_class, attr_name, None)
        if callable(attr) and getattr(attr, '_insights_stance', False):
            stance_id = getattr(attr, '_insights_stance_id', attr_name)
            stance_desc = getattr(attr, '_insights_stance_description', '')
            stance_path = getattr(attr, '_insights_stance_path', None) or default_path

            stances[stance_id] = {
                'id': stance_id,
                'method_name': attr_name,
                'description': stance_desc,
                'path': stance_path,
                'page_class': page_class.__name__,
                'method': attr,
            }

    return stances


def discover_stances_on_instance(instance: object) -> dict[str, dict[str, Any]]:
    """Discover all @stance decorated methods on a page instance.

    Args:
        instance: The page instance to inspect

    Returns:
        Dict mapping stance IDs to their metadata with bound methods
    """
    stances: dict[str, dict[str, Any]] = {}

    # Get page path from PAGE dict if available
    page_info = getattr(instance.__class__, 'PAGE', {})
    default_path = page_info.get('path', '/')

    for attr_name in dir(instance):
        if attr_name.startswith('_'):
            continue

        attr = getattr(instance, attr_name, None)
        if callable(attr) and getattr(attr, '_insights_stance', False):
            stance_id = getattr(attr, '_insights_stance_id', attr_name)
            stance_desc = getattr(attr, '_insights_stance_description', '')
            stance_path = getattr(attr, '_insights_stance_path', None) or default_path

            stances[stance_id] = {
                'id': stance_id,
                'method_name': attr_name,
                'description': stance_desc,
                'path': stance_path,
                'page_class': instance.__class__.__name__,
                'method': attr,  # Bound method
            }

    return stances
