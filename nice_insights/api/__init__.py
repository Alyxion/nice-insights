"""REST API for nice-insights."""

from .routes import register_api_routes, router

__all__ = [
    'register_api_routes',
    'router',
]
