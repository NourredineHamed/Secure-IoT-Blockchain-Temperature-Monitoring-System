"""
Abstract base class defining the storage backend interface for the blockchain.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class StorageInterface(ABC):
    """
    Abstract interface for persisting and loading blockchain state.
    Allows swappable backends (in-memory, JSON files, SQLite, PostgreSQL, etc.).
    """

    @abstractmethod
    def save_chain(self, blocks: List[Dict[str, Any]]) -> None:
        """Persist the entire list of block representations."""
        pass

    @abstractmethod
    def load_chain(self) -> List[Dict[str, Any]]:
        """Load and return all persisted block representations in order."""
        pass

    @abstractmethod
    def append_block(self, block: Dict[str, Any]) -> None:
        """Append a single block representation to the persistent storage."""
        pass

    @abstractmethod
    def clear(self) -> None:
        """Clear all stored blocks."""
        pass
