"""Connector registry and initialization."""

from typing import Dict, List, Type
from .base import BaseConnector
from .kiwix import KiwixConnector
from .filesystem import FileSystemConnector

# Registry of available connectors
CONNECTOR_REGISTRY: Dict[str, Type[BaseConnector]] = {
    'kiwix': KiwixConnector,
    'filesystem': FileSystemConnector,
}


def get_connector_class(connector_name: str) -> Type[BaseConnector]:
    """
    Get connector class by name.
    
    Args:
        connector_name: Name of the connector
    
    Returns:
        Connector class
    
    Raises:
        ValueError: If connector not found
    """
    if connector_name not in CONNECTOR_REGISTRY:
        raise ValueError(f"Unknown connector: {connector_name}")
    
    return CONNECTOR_REGISTRY[connector_name]


def list_available_connectors() -> List[str]:
    """Get list of available connector names."""
    return list(CONNECTOR_REGISTRY.keys())


__all__ = [
    'BaseConnector',
    'KiwixConnector',
    'FileSystemConnector',
    'CONNECTOR_REGISTRY',
    'get_connector_class',
    'list_available_connectors',
]
