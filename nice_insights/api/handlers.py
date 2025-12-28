"""Business logic for API endpoints."""

from __future__ import annotations

import json
from typing import Any

import asyncio

from ..core.decorators import discover_commands_on_instance, discover_stances_on_instance
from ..core.registry import InsightsRegistry
from .models import (
    AppStateResponse,
    ClearLogsResponse,
    CommandInfo,
    CommandResponse,
    ConsoleLogEntry,
    ConsoleLogsResponse,
    ElementNode,
    HierarchyResponse,
    PageInfo,
    PagesResponse,
    ScreenshotResponse,
    SessionListResponse,
    SessionResponse,
    StanceExecuteResponse,
    StanceInfoResponse,
    StancesResponse,
    TabListResponse,
    TabResponse,
)


class InsightsAPIHandler:
    """Business logic for API endpoints."""

    @staticmethod
    def list_sessions() -> SessionListResponse:
        """List all active client sessions."""
        registry = InsightsRegistry()
        sessions = []

        for session in registry.get_all_sessions():
            # Get commands for current page instance
            commands: list[CommandInfo] = []
            if session.page_instance:
                cmd_dict = discover_commands_on_instance(session.page_instance)
                commands = [
                    CommandInfo(name=name, description=info['description'])
                    for name, info in cmd_dict.items()
                ]

            sessions.append(SessionResponse(
                client_id=session.client_id,
                tab_id=session.tab_id,
                connected_at=session.connected_at,
                current_path=session.current_path,
                commands=commands,
            ))

        return SessionListResponse(sessions=sessions)

    @staticmethod
    def list_tabs() -> TabListResponse:
        """List all tracked browser tabs with active sessions.

        Only returns tabs that have an active session (living tabs).
        Dead tabs (session disconnected) are automatically filtered out.
        Results are sorted by last_seen (newest first).
        """
        registry = InsightsRegistry()
        tabs = []

        for tab in registry.get_all_tabs():
            # Only include tabs with an active session (living tabs)
            if not tab.current_session_id:
                continue
            session = registry.get_session(tab.current_session_id)
            if not session:
                continue  # Session was disconnected, tab is dead

            tabs.append(TabResponse(
                tab_id=tab.tab_id,
                current_session_id=tab.current_session_id,
                current_path=session.current_path,
                first_seen=tab.first_seen,
                last_seen=tab.last_seen,
                session_count=len(tab.session_history),
            ))

        # Sort by last_seen (newest first)
        tabs.sort(key=lambda t: t.last_seen, reverse=True)

        return TabListResponse(tabs=tabs)

    @staticmethod
    def get_session(client_id: str) -> SessionResponse | None:
        """Get details for a specific session."""
        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return None

        # Get commands for current page instance
        commands: list[CommandInfo] = []
        if session.page_instance:
            cmd_dict = discover_commands_on_instance(session.page_instance)
            commands = [
                CommandInfo(name=name, description=info['description'])
                for name, info in cmd_dict.items()
            ]

        return SessionResponse(
            client_id=session.client_id,
            tab_id=session.tab_id,
            connected_at=session.connected_at,
            current_path=session.current_path,
            commands=commands,
        )

    @staticmethod
    async def execute_command(
        client_id: str,
        command_name: str,
        args: dict,
    ) -> CommandResponse:
        """Execute a command on a specific session."""
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return CommandResponse(success=False, error='Session not found')

        if not session.component:
            return CommandResponse(success=False, error='No component attached')

        # Get the NiceGUI client to enter proper slot context
        client = Client.instances.get(client_id)
        if not client:
            return CommandResponse(success=False, error='Client not found')

        # Execute command within client context for UI operations
        with client:
            result = session.component.execute_command(command_name, **args)

        if result['success']:
            # Try to serialize result
            try:
                serialized = json.loads(json.dumps(result.get('result')))
                return CommandResponse(success=True, result={'value': serialized})
            except (TypeError, ValueError):
                return CommandResponse(
                    success=True,
                    result={'value': str(result.get('result'))},
                )
        else:
            return CommandResponse(success=False, error=result.get('error'))

    @staticmethod
    def get_console_logs(
        client_id: str,
        limit: int = 100,
        level: str | None = None,
        offset: int = 0,
    ) -> ConsoleLogsResponse:
        """Get console logs for a session."""
        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return ConsoleLogsResponse(logs=[], total=0)

        logs = session.console_logs

        # Filter by level if specified
        if level:
            logs = [log for log in logs if log.get('level') == level]

        total = len(logs)

        # Apply offset and limit
        logs = logs[offset:offset + limit]

        return ConsoleLogsResponse(
            logs=[
                ConsoleLogEntry(
                    level=log.get('level', 'log'),
                    message=log.get('message', ''),
                    timestamp=log.get('timestamp', ''),
                )
                for log in logs
            ],
            total=total,
        )

    @staticmethod
    def clear_console_logs(client_id: str) -> ClearLogsResponse:
        """Clear console logs for a session."""
        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return ClearLogsResponse(success=False, cleared_count=0)

        count = len(session.console_logs)
        registry.clear_console_logs(client_id)

        return ClearLogsResponse(success=True, cleared_count=count)

    @staticmethod
    async def capture_screenshot(
        client_id: str,
        format: str = 'jpeg',
        quality: float = 0.8,
    ) -> ScreenshotResponse:
        """Capture a screenshot of the session's current view."""
        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return ScreenshotResponse(success=False, error='Session not found')

        if not session.component:
            return ScreenshotResponse(success=False, error='No component attached')

        result = await session.component.capture_screenshot(
            format=format,
            quality=quality,
        )

        if result['success']:
            return ScreenshotResponse(
                success=True,
                data=result.get('data'),
                format=result.get('format'),
                width=result.get('width'),
                height=result.get('height'),
            )
        else:
            return ScreenshotResponse(success=False, error=result.get('error'))

    @staticmethod
    def get_app_state(client_id: str) -> AppStateResponse:
        """Get the app state for a session."""
        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return AppStateResponse(client_id=client_id, path='', state={})

        # Extract serializable state from page instance
        state: dict[str, Any] = {}
        if session.page_instance:
            for key in dir(session.page_instance):
                if key.startswith('_'):
                    continue
                try:
                    value = getattr(session.page_instance, key)
                    # Skip methods
                    if callable(value):
                        continue
                    # Attempt JSON serialization
                    json.dumps(value)
                    state[key] = value
                except (TypeError, ValueError, AttributeError):
                    # Not serializable, convert to string
                    try:
                        state[key] = str(value)
                    except Exception:
                        pass

        return AppStateResponse(
            client_id=client_id,
            path=session.current_path,
            state=state,
        )

    @staticmethod
    def list_pages() -> PagesResponse:
        """List all registered pages and their commands."""
        registry = InsightsRegistry()
        pages = []

        for path, page_info in registry.pages.items():
            commands = [
                CommandInfo(
                    name=name,
                    description=info.get('description', ''),
                )
                for name, info in page_info.commands.items()
            ]
            pages.append(PageInfo(
                path=page_info.path,
                label=page_info.label,
                class_name=page_info.class_name,
                commands=commands,
            ))

        return PagesResponse(pages=pages)

    @staticmethod
    def list_stances() -> StancesResponse:
        """List all registered stances across all sessions."""
        registry = InsightsRegistry()
        stances: list[StanceInfoResponse] = []

        # Get stances from global registry
        for stance_info in registry.get_all_stances():
            stances.append(StanceInfoResponse(
                id=stance_info.id,
                description=stance_info.description,
                path=stance_info.path,
                page_class=stance_info.page_class_name,
            ))

        # Also discover stances from active sessions' page instances
        seen_ids = {s.id for s in stances}
        for session in registry.get_all_sessions():
            if session.page_instance:
                instance_stances = discover_stances_on_instance(session.page_instance)
                for stance_id, info in instance_stances.items():
                    if stance_id not in seen_ids:
                        stances.append(StanceInfoResponse(
                            id=stance_id,
                            description=info['description'],
                            path=info['path'],
                            page_class=info['page_class'],
                        ))
                        seen_ids.add(stance_id)

        return StancesResponse(stances=stances)

    @staticmethod
    async def execute_stance(
        stance_id: str,
        wait: float = 0.3,
    ) -> StanceExecuteResponse:
        """Execute a stance to bring a session into a specific state.

        This finds a session with the stance and executes it.
        Use the session_id in the response to then call screenshot.
        """
        from nicegui import Client

        registry = InsightsRegistry()

        # Find a session that has this stance
        target_session = None
        stance_method = None
        stance_path = '/'

        for session in registry.get_all_sessions():
            if session.page_instance:
                instance_stances = discover_stances_on_instance(session.page_instance)
                if stance_id in instance_stances:
                    target_session = session
                    stance_method = instance_stances[stance_id]['method']
                    stance_path = instance_stances[stance_id]['path']
                    break

        if not target_session or not stance_method:
            return StanceExecuteResponse(
                success=False,
                stance_id=stance_id,
                path='/',
                error=f'Stance {stance_id} not found in any active session',
            )

        # Get the NiceGUI client to enter proper slot context
        client = Client.instances.get(target_session.client_id)
        if not client:
            return StanceExecuteResponse(
                success=False,
                stance_id=stance_id,
                path=stance_path,
                session_id=target_session.client_id,
                error='Client not found - session may have disconnected',
            )

        # Execute the stance within the client's context
        # This ensures the slot stack is properly set up for UI operations
        try:
            with client:
                stance_method()
        except Exception as e:
            return StanceExecuteResponse(
                success=False,
                stance_id=stance_id,
                path=stance_path,
                session_id=target_session.client_id,
                error=f'Stance execution failed: {e}',
            )

        # Wait for UI to update
        if wait > 0:
            await asyncio.sleep(wait)

        return StanceExecuteResponse(
            success=True,
            stance_id=stance_id,
            path=stance_path,
            session_id=target_session.client_id,
        )

    @staticmethod
    async def navigate_session(client_id: str, path: str) -> dict:
        """Navigate a session to a new path.

        Uses NiceGUI's client.navigate to change the page.
        """
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return {'success': False, 'error': 'Session not found'}

        client = Client.instances.get(client_id)
        if not client:
            return {'success': False, 'error': 'Client not found'}

        try:
            # Use JavaScript to navigate since client.navigate isn't available
            await client.run_javascript(f'window.location.href = "{path}"')
            return {'success': True, 'path': path}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    async def get_viewport(client_id: str) -> dict:
        """Get viewport dimensions from the target app."""
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return {'error': 'Session not found'}

        client = Client.instances.get(client_id)
        if not client:
            return {'error': 'Client not found'}

        try:
            result = await client.run_javascript('''
                ({
                    width: window.innerWidth,
                    height: window.innerHeight,
                    scrollX: window.scrollX,
                    scrollY: window.scrollY,
                    devicePixelRatio: window.devicePixelRatio
                })
            ''', timeout=5)
            return result if result else {'error': 'No response'}
        except Exception as e:
            return {'error': str(e)}

    @staticmethod
    async def click_at(client_id: str, x: int, y: int) -> dict:
        """Simulate a click at coordinates in the target app.

        Uses JavaScript to find and click the element at the given coordinates.
        The coordinates are expected to be from a screen capture of the full page.
        """
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return {'success': False, 'error': 'Session not found'}

        client = Client.instances.get(client_id)
        if not client:
            return {'success': False, 'error': 'Client not found'}

        try:
            # Use elementFromPoint to find and click the element
            # Account for any scroll position since screen capture shows scrolled content
            js_code = f'''
            (function() {{
                // The coordinates from screen capture are visual coordinates
                // We need to account for scroll position
                const scrollX = window.scrollX || window.pageXOffset;
                const scrollY = window.scrollY || window.pageYOffset;

                // For elementFromPoint, we need viewport-relative coordinates
                // Screen capture shows the viewport, so coordinates should be relative to viewport
                const viewX = {x};
                const viewY = {y};

                const element = document.elementFromPoint(viewX, viewY);
                if (element) {{
                    // Focus the element first (helps with some controls)
                    if (element.focus) element.focus();

                    // Create and dispatch mouse events for proper interaction
                    const rect = element.getBoundingClientRect();
                    const eventInit = {{
                        bubbles: true,
                        cancelable: true,
                        clientX: viewX,
                        clientY: viewY,
                        screenX: viewX,
                        screenY: viewY,
                        view: window,
                        button: 0,
                        buttons: 1
                    }};

                    element.dispatchEvent(new MouseEvent('mousedown', eventInit));
                    element.dispatchEvent(new MouseEvent('mouseup', eventInit));
                    element.dispatchEvent(new MouseEvent('click', eventInit));

                    // For input elements, also dispatch input/change events
                    if (element.tagName === 'INPUT' && (element.type === 'radio' || element.type === 'checkbox')) {{
                        element.checked = !element.checked;
                        element.dispatchEvent(new Event('change', {{ bubbles: true }}));
                    }}

                    return {{
                        success: true,
                        element: element.tagName,
                        id: element.id || null,
                        classes: element.className || null,
                        clickedAt: {{ x: viewX, y: viewY }}
                    }};
                }} else {{
                    return {{
                        success: false,
                        error: 'No element at coordinates',
                        viewport: {{ width: window.innerWidth, height: window.innerHeight }},
                        clickedAt: {{ x: viewX, y: viewY }}
                    }};
                }}
            }})()
            '''
            result = await client.run_javascript(js_code, timeout=5)
            return result if result else {'success': False, 'error': 'No response'}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    async def right_click_at(client_id: str, x: int, y: int) -> dict:
        """Simulate a right-click at coordinates in the target app.

        Uses JavaScript to find and right-click the element at the given coordinates.
        """
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return {'success': False, 'error': 'Session not found'}

        client = Client.instances.get(client_id)
        if not client:
            return {'success': False, 'error': 'Client not found'}

        try:
            js_code = f'''
            (function() {{
                const viewX = {x};
                const viewY = {y};

                const element = document.elementFromPoint(viewX, viewY);
                if (element) {{
                    if (element.focus) element.focus();

                    const eventInit = {{
                        bubbles: true,
                        cancelable: true,
                        clientX: viewX,
                        clientY: viewY,
                        screenX: viewX,
                        screenY: viewY,
                        view: window,
                        button: 2,
                        buttons: 2
                    }};

                    element.dispatchEvent(new MouseEvent('mousedown', eventInit));
                    element.dispatchEvent(new MouseEvent('mouseup', eventInit));
                    element.dispatchEvent(new MouseEvent('contextmenu', eventInit));

                    return {{
                        success: true,
                        element: element.tagName,
                        id: element.id || null,
                        classes: element.className || null,
                        clickedAt: {{ x: viewX, y: viewY }}
                    }};
                }} else {{
                    return {{
                        success: false,
                        error: 'No element at coordinates',
                        clickedAt: {{ x: viewX, y: viewY }}
                    }};
                }}
            }})()
            '''
            result = await client.run_javascript(js_code, timeout=5)
            return result if result else {'success': False, 'error': 'No response'}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    async def scroll_at(client_id: str, x: int, y: int, delta_x: float, delta_y: float) -> dict:
        """Simulate a scroll at coordinates in the target app.

        Uses JavaScript to scroll at the given coordinates.
        delta_y > 0 means scrolling down, delta_y < 0 means scrolling up.
        """
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return {'success': False, 'error': 'Session not found'}

        client = Client.instances.get(client_id)
        if not client:
            return {'success': False, 'error': 'Client not found'}

        try:
            js_code = f'''
            (function() {{
                const viewX = {x};
                const viewY = {y};
                const deltaX = {delta_x};
                const deltaY = {delta_y};

                const element = document.elementFromPoint(viewX, viewY);
                if (element) {{
                    // Find scrollable parent or use the element itself
                    let scrollTarget = element;
                    let parent = element;
                    while (parent) {{
                        const style = window.getComputedStyle(parent);
                        const overflowY = style.overflowY;
                        const overflowX = style.overflowX;
                        if (overflowY === 'auto' || overflowY === 'scroll' ||
                            overflowX === 'auto' || overflowX === 'scroll') {{
                            scrollTarget = parent;
                            break;
                        }}
                        parent = parent.parentElement;
                    }}

                    // If no scrollable parent found, scroll the window
                    if (scrollTarget === element) {{
                        window.scrollBy(deltaX, deltaY);
                    }} else {{
                        scrollTarget.scrollBy(deltaX, deltaY);
                    }}

                    // Also dispatch wheel event for elements that listen
                    const wheelEvent = new WheelEvent('wheel', {{
                        bubbles: true,
                        cancelable: true,
                        clientX: viewX,
                        clientY: viewY,
                        deltaX: deltaX,
                        deltaY: deltaY,
                        deltaMode: 0
                    }});
                    element.dispatchEvent(wheelEvent);

                    return {{
                        success: true,
                        element: element.tagName,
                        scrolledBy: {{ x: deltaX, y: deltaY }},
                        position: {{ x: viewX, y: viewY }}
                    }};
                }} else {{
                    // Fallback: scroll window
                    window.scrollBy(deltaX, deltaY);
                    return {{
                        success: true,
                        element: 'window',
                        scrolledBy: {{ x: deltaX, y: deltaY }}
                    }};
                }}
            }})()
            '''
            result = await client.run_javascript(js_code, timeout=5)
            return result if result else {'success': False, 'error': 'No response'}
        except Exception as e:
            return {'success': False, 'error': str(e)}

    @staticmethod
    def get_hierarchy(client_id: str) -> HierarchyResponse:
        """Get the element hierarchy for a session.

        Returns a tree structure of NiceGUI elements in the session.
        """
        from nicegui import Client

        registry = InsightsRegistry()
        session = registry.get_session(client_id)

        if not session:
            return HierarchyResponse(client_id=client_id, root_elements=[])

        # Get the client to access its elements
        client = Client.instances.get(client_id)
        if not client:
            return HierarchyResponse(client_id=client_id, root_elements=[])

        def element_to_node(element: Any) -> ElementNode:
            """Convert a NiceGUI element to an ElementNode."""
            # Get element type from class name
            element_type = type(element).__name__.lower()

            # Get classes
            classes = ''
            if hasattr(element, '_classes'):
                classes = ' '.join(element._classes) if element._classes else ''

            # Get text content if available
            text = None
            if hasattr(element, '_props') and 'label' in element._props:
                text = str(element._props['label'])
            elif hasattr(element, 'text'):
                text = str(element.text) if element.text else None

            # Get useful props
            props = {}
            if hasattr(element, '_props'):
                for key in ['icon', 'color', 'size', 'name', 'value']:
                    if key in element._props:
                        props[key] = str(element._props[key])

            # Build children recursively
            children = []
            if hasattr(element, 'default_slot') and element.default_slot:
                for child in element.default_slot.children:
                    children.append(element_to_node(child))

            return ElementNode(
                id=str(element.id),
                type=element_type,
                classes=classes,
                text=text,
                props=props,
                children=children,
            )

        # Get root elements from the client's layout
        root_elements = []
        try:
            if hasattr(client, 'layout') and client.layout:
                root_elements.append(element_to_node(client.layout))
        except Exception:
            pass  # If we can't access layout, return empty

        return HierarchyResponse(
            client_id=client_id,
            root_elements=root_elements,
        )
