"""Pydantic models for API request/response."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel


class CommandInfo(BaseModel):
    """Information about a command."""

    name: str
    description: str


class SessionResponse(BaseModel):
    """Response model for a single session."""

    client_id: str
    tab_id: str | None = None  # Persistent tab ID (survives page refresh)
    connected_at: datetime
    current_path: str
    commands: list[CommandInfo]


class SessionListResponse(BaseModel):
    """Response model for listing sessions."""

    sessions: list[SessionResponse]


class TabResponse(BaseModel):
    """Response model for a single tab."""

    tab_id: str
    current_session_id: str | None = None
    current_path: str | None = None
    first_seen: datetime
    last_seen: datetime
    session_count: int  # Number of sessions in history


class TabListResponse(BaseModel):
    """Response model for listing tabs."""

    tabs: list[TabResponse]


class CommandRequest(BaseModel):
    """Request model for executing a command."""

    command_name: str
    args: dict = {}


class CommandResponse(BaseModel):
    """Response model for command execution."""

    success: bool
    result: dict | None = None
    error: str | None = None


class ConsoleLogEntry(BaseModel):
    """A single console log entry."""

    level: str
    message: str
    timestamp: str


class ConsoleLogsResponse(BaseModel):
    """Response model for console logs."""

    logs: list[ConsoleLogEntry]
    total: int


class ScreenshotRequest(BaseModel):
    """Request model for screenshot capture."""

    format: str = 'jpeg'
    quality: float = 0.8


class ScreenshotResponse(BaseModel):
    """Response model for screenshot capture."""

    success: bool
    data: str | None = None  # base64 encoded
    format: str | None = None
    width: int | None = None
    height: int | None = None
    error: str | None = None


class PageInfo(BaseModel):
    """Information about a registered page."""

    path: str
    label: str
    class_name: str
    commands: list[CommandInfo]


class PagesResponse(BaseModel):
    """Response model for listing pages."""

    pages: list[PageInfo]


class AppStateResponse(BaseModel):
    """Response model for app state."""

    client_id: str
    path: str
    state: dict


class ClearLogsResponse(BaseModel):
    """Response model for clearing logs."""

    success: bool
    cleared_count: int


class StanceInfoResponse(BaseModel):
    """Information about a registered stance."""

    id: str
    description: str
    path: str
    page_class: str


class StancesResponse(BaseModel):
    """Response model for listing stances."""

    stances: list[StanceInfoResponse]


class StanceExecuteRequest(BaseModel):
    """Request model for executing a stance."""

    wait: float = 0.3  # Wait time after stance execution for UI to update


class StanceExecuteResponse(BaseModel):
    """Response model for stance execution."""

    success: bool
    stance_id: str
    path: str
    session_id: str | None = None  # The session where stance was executed
    error: str | None = None


class ElementNode(BaseModel):
    """A single element in the hierarchy tree."""

    id: str
    type: str
    classes: str = ''
    text: str | None = None
    props: dict = {}
    children: list['ElementNode'] = []


class HierarchyResponse(BaseModel):
    """Response model for element hierarchy."""

    client_id: str
    root_elements: list[ElementNode]
