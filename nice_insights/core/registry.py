"""Global registry for sessions, pages, and commands."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, Callable, TYPE_CHECKING

if TYPE_CHECKING:
    from ..injectable.component import InsightsComponent


@dataclass
class StanceInfo:
    """Information about a registered stance."""

    id: str
    description: str
    path: str
    page_class_name: str
    page_class: type
    method_name: str


@dataclass
class PageInfo:
    """Information about a discovered page class."""

    path: str
    label: str
    class_name: str
    page_class: type
    commands: dict[str, Callable]  # method_name -> method
    stances: dict[str, StanceInfo] = field(default_factory=dict)  # stance_id -> StanceInfo


@dataclass
class SessionInfo:
    """Information about a connected client session."""

    client_id: str
    connected_at: datetime
    current_path: str = '/'
    tab_id: str | None = None  # Persistent tab ID (survives page refresh)
    page_instance: Any | None = None
    component: InsightsComponent | None = None
    console_logs: list[dict] = field(default_factory=list)
    custom_state: dict = field(default_factory=dict)


@dataclass
class TabInfo:
    """Information about a browser tab (groups sessions)."""

    tab_id: str
    current_session_id: str | None = None  # Most recent session for this tab
    session_history: list[str] = field(default_factory=list)  # All session IDs
    first_seen: datetime = field(default_factory=datetime.now)
    last_seen: datetime = field(default_factory=datetime.now)


class InsightsRegistry:
    """Global registry for pages, sessions, and commands.

    This is a thread-safe singleton that tracks all active sessions
    and registered pages with their commands.
    """

    _instance: InsightsRegistry | None = None
    _lock = threading.Lock()

    def __new__(cls) -> InsightsRegistry:
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = super().__new__(cls)
                    cls._instance._init()
        return cls._instance

    def _init(self) -> None:
        """Initialize the registry."""
        self.pages: dict[str, PageInfo] = {}  # path -> PageInfo
        self.sessions: dict[str, SessionInfo] = {}  # client_id -> SessionInfo
        self.tabs: dict[str, TabInfo] = {}  # tab_id -> TabInfo
        self.stances: dict[str, StanceInfo] = {}  # stance_id -> StanceInfo (global)
        self.global_commands: dict[str, Callable] = {}  # Global commands
        self._sessions_lock = threading.Lock()

    # Page registration methods
    def register_page(
        self,
        path: str,
        page_class: type,
        label: str = '',
        commands: dict[str, Callable] | None = None,
    ) -> None:
        """Register a page class with its commands."""
        self.pages[path] = PageInfo(
            path=path,
            label=label or page_class.__name__,
            class_name=page_class.__name__,
            page_class=page_class,
            commands=commands or {},
        )

    def get_page(self, path: str) -> PageInfo | None:
        """Get page info by path."""
        return self.pages.get(path)

    def get_all_pages(self) -> list[PageInfo]:
        """Get all registered pages."""
        return list(self.pages.values())

    # Session management
    def register_session(
        self,
        client_id: str,
        path: str = '/',
        tab_id: str | None = None,
    ) -> SessionInfo:
        """Register a new client session."""
        with self._sessions_lock:
            if client_id not in self.sessions:
                self.sessions[client_id] = SessionInfo(
                    client_id=client_id,
                    connected_at=datetime.now(),
                    current_path=path,
                    tab_id=tab_id,
                )
                # Update tab tracking
                if tab_id:
                    self._update_tab_unlocked(tab_id, client_id)
            return self.sessions[client_id]

    def update_tab(self, tab_id: str, client_id: str) -> None:
        """Update tab info when a session connects."""
        with self._sessions_lock:
            self._update_tab_unlocked(tab_id, client_id)

    def _update_tab_unlocked(self, tab_id: str, client_id: str) -> None:
        """Update tab info (must hold lock)."""
        now = datetime.now()
        if tab_id not in self.tabs:
            self.tabs[tab_id] = TabInfo(
                tab_id=tab_id,
                current_session_id=client_id,
                session_history=[client_id],
                first_seen=now,
                last_seen=now,
            )
        else:
            tab = self.tabs[tab_id]
            tab.current_session_id = client_id
            tab.last_seen = now
            if client_id not in tab.session_history:
                tab.session_history.append(client_id)

    def unregister_session(self, client_id: str) -> None:
        """Remove a client session."""
        with self._sessions_lock:
            self.sessions.pop(client_id, None)

    def get_session(self, client_id: str) -> SessionInfo | None:
        """Get session info by client ID."""
        return self.sessions.get(client_id)

    def get_all_sessions(self) -> list[SessionInfo]:
        """Get all active sessions."""
        return list(self.sessions.values())

    # Tab management
    def get_tab(self, tab_id: str) -> TabInfo | None:
        """Get tab info by tab ID."""
        return self.tabs.get(tab_id)

    def get_all_tabs(self) -> list[TabInfo]:
        """Get all tracked tabs."""
        return list(self.tabs.values())

    def get_session_for_tab(self, tab_id: str) -> SessionInfo | None:
        """Get the current active session for a tab."""
        tab = self.tabs.get(tab_id)
        if tab and tab.current_session_id:
            return self.sessions.get(tab.current_session_id)
        return None

    # Session state updates
    def update_session_path(
        self,
        client_id: str,
        path: str,
        page_instance: Any = None,
    ) -> None:
        """Update session's current path and page instance."""
        session = self.get_session(client_id)
        if session:
            session.current_path = path
            if page_instance is not None:
                session.page_instance = page_instance

    def set_session_component(
        self,
        client_id: str,
        component: InsightsComponent,
    ) -> None:
        """Set the InsightsComponent for a session."""
        session = self.get_session(client_id)
        if session:
            session.component = component

    def add_console_log(self, client_id: str, log_entry: dict) -> None:
        """Add a console log entry to a session."""
        from .config import config

        session = self.get_session(client_id)
        if session:
            session.console_logs.append(log_entry)
            # Trim to max size
            if len(session.console_logs) > config.log_buffer_size:
                session.console_logs = session.console_logs[-config.log_buffer_size:]

    def clear_console_logs(self, client_id: str) -> None:
        """Clear console logs for a session."""
        session = self.get_session(client_id)
        if session:
            session.console_logs.clear()

    # Stance management
    def register_stance(
        self,
        stance_id: str,
        description: str,
        path: str,
        page_class: type,
        method_name: str,
    ) -> None:
        """Register a stance globally."""
        self.stances[stance_id] = StanceInfo(
            id=stance_id,
            description=description,
            path=path,
            page_class_name=page_class.__name__,
            page_class=page_class,
            method_name=method_name,
        )

    def get_stance(self, stance_id: str) -> StanceInfo | None:
        """Get stance info by ID."""
        return self.stances.get(stance_id)

    def get_all_stances(self) -> list[StanceInfo]:
        """Get all registered stances."""
        return list(self.stances.values())
