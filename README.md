# Nice Insights

Debug and introspection toolkit for NiceGUI applications. Designed for AI/MCP integration to enable automated UI testing and screenshot capture.

## Features

- **Injectable Component**: Captures browser console logs, enables screenshots, exposes commands
- **REST API**: Query sessions, execute commands, capture screenshots programmatically
- **Stances**: Define predefined page states for consistent screenshot capture
- **Production Safe**: All features gated by `NICE_INSIGHTS_DEBUG=1` environment variable
- **No External Dependencies**: Screenshot library vendored locally (no CDN calls)

## Installation

```bash
poetry add nice-insights
```

## Quick Start

### 1. Enable in your target app

```python
from nicegui import ui
from nice_insights import command, stance, inject_insights, enable

# Enable the insights system (only active when NICE_INSIGHTS_DEBUG=1)
enable()

class DashboardPage:
    PAGE = {'path': '/', 'label': 'Dashboard'}

    def __init__(self):
        self.counter = 0
        self.error_message = None

    # === STANCES: Predefined states for testing/screenshots ===

    @stance(id='dashboard_default', description='Dashboard in default state')
    def stance_default(self):
        self.counter = 0
        self.error_message = None
        self._rebuild_ui()

    @stance(id='dashboard_error', description='Dashboard showing error state')
    def stance_error(self):
        self.error_message = 'Failed to load data!'
        self._rebuild_ui()

    # === COMMANDS: Actions that can be triggered via API ===

    @command(description='Increment the counter')
    def increment(self):
        self.counter += 1
        self._update_display()
        return self.counter

    @command(description='Reset counter to zero')
    def reset(self):
        self.counter = 0
        self._update_display()

    def build(self):
        with ui.column():
            self.label = ui.label(f'Counter: {self.counter}')
            ui.button('Increment', on_click=self.increment)

        # Inject insights component (no-op if disabled)
        inject_insights(self)

@ui.page('/')
def index():
    page = DashboardPage()
    page.build()

if __name__ == '__main__':
    ui.run(port=8080, show=False)
```

### 2. Run with debugging enabled

```bash
NICE_INSIGHTS_DEBUG=1 python your_app.py
```

### 3. Use the REST API

```bash
# List active sessions
curl http://localhost:8080/_insights/sessions

# List available stances
curl http://localhost:8080/_insights/stances

# Execute a stance (returns session_id)
curl "http://localhost:8080/_insights/stances/dashboard_error/execute"

# Capture screenshot
curl "http://localhost:8080/_insights/sessions/{session_id}/screenshot"

# Get app state
curl "http://localhost:8080/_insights/sessions/{session_id}/state"

# Execute a command
curl -X POST "http://localhost:8080/_insights/sessions/{session_id}/command" \
  -H "Content-Type: application/json" \
  -d '{"command_name": "increment", "args": {}}'
```

## Concepts

### Sessions

Each browser tab/window connected to your NiceGUI app is a **session**. Sessions are identified by a unique `client_id`. The API operates on sessions to capture screenshots, execute commands, and inspect state.

### Commands

Methods decorated with `@command` are exposed via the REST API. They can be executed remotely to trigger actions in the app (e.g., refresh data, toggle settings).

```python
@command(description='Refresh the data table')
def refresh_data(self):
    self.data = fetch_fresh_data()
    self.table.refresh()
```

### Stances

A **stance** is a predefined page state. Use stances to set up specific UI states for consistent screenshot capture. This is especially useful for:

- Automated visual regression testing
- Generating documentation screenshots
- MCP/AI-driven UI exploration

```python
@stance(id='settings_dark_mode', description='Settings with dark mode enabled')
def stance_dark_mode(self):
    self.dark_mode = True
    self._rebuild_ui()
```

**Workflow for MCP integration:**
1. `GET /_insights/stances` - List available stances
2. `GET /_insights/stances/{id}/execute` - Execute stance, get `session_id`
3. `GET /_insights/sessions/{session_id}/screenshot` - Capture the result

## REST API Reference

All endpoints are prefixed with `/_insights/`:

### Sessions

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/sessions` | List all active sessions |
| GET | `/sessions/{id}` | Get session details and available commands |
| GET | `/sessions/{id}/state` | Get serializable app state |
| GET | `/sessions/{id}/screenshot` | Capture screenshot (JPEG by default) |
| GET | `/sessions/{id}/logs` | Get console logs |
| DELETE | `/sessions/{id}/logs` | Clear console logs |
| POST | `/sessions/{id}/command` | Execute a command |

### Screenshot Parameters

```
GET /_insights/sessions/{id}/screenshot?format=jpeg&quality=0.8
```

- `format`: `jpeg` (default) or `png`
- `quality`: 0.0-1.0 for JPEG quality (default: 0.8)

### Stances

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/stances` | List all registered stances |
| GET | `/stances/{id}/execute` | Execute a stance |

### Execute Stance Parameters

```
GET /_insights/stances/{id}/execute?wait=0.3
```

- `wait`: Seconds to wait after execution for UI to update (default: 0.3)

### Pages

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/pages` | List registered pages and their commands |

## Configuration

| Environment Variable | Description |
|---------------------|-------------|
| `NICE_INSIGHTS_DEBUG` | Set to `1`, `true`, or `yes` to enable |

When disabled, all nice-insights functionality is completely inactive:
- `inject_insights()` becomes a no-op
- API routes are not registered
- No performance overhead

## Architecture

```
┌─────────────────────────────────────────────────────────┐
│                    Your NiceGUI App                      │
│                    (port 8080)                           │
│  ┌─────────────────────────────────────────────────┐    │
│  │              InsightsComponent                   │    │
│  │  - Intercepts console.log/warn/error            │    │
│  │  - Watches navigation events                     │    │
│  │  - Captures screenshots via modern-screenshot    │    │
│  │  - Exposes @command and @stance methods         │    │
│  └─────────────────────────────────────────────────┘    │
│                          │                               │
│                          ▼                               │
│  ┌─────────────────────────────────────────────────┐    │
│  │              REST API (/_insights/*)             │    │
│  │  - Session management                            │    │
│  │  - Command execution                             │    │
│  │  - Screenshot capture                            │    │
│  │  - Stance execution                              │    │
│  └─────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────┘
                           │
                           ▼
              ┌────────────────────────┐
              │   MCP / External Tool   │
              │   (e.g., Claude Code)   │
              └────────────────────────┘
```

## Development

```bash
# Install dependencies
poetry install

# Run the demo app
NICE_INSIGHTS_DEBUG=1 poetry run python examples/demo_app.py

# Test the API
curl http://localhost:8080/_insights/sessions
curl http://localhost:8080/_insights/stances
```

## License

MIT
