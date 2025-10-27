"""API module for the offline search engine."""

from .server import create_app, OfflineSearchAPI

__all__ = ['create_app', 'OfflineSearchAPI']
