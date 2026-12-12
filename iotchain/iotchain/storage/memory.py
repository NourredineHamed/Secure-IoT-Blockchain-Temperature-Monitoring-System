"""
In-memory storage implementation for tests, simulation nodes, and temporary chains.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List
from .base import StorageInterface


class MemoryStorage(StorageInterface):
    """
    Ephemerally stores blocks in a Python list.
    Safe for rapid testing, multi-node consensus simulation, and isolated runs.
    """

    def __init__(self, initial_blocks: List[Dict[str, Any]] | None = None) -> None:
        self._blocks: List[Dict[str, Any]] = copy.deepcopy(initial_blocks) if initial_blocks else []

    def save_chain(self, blocks: List[Dict[str, Any]]) -> None:
        self._blocks = copy.deepcopy(blocks)

    def load_chain(self) -> List[Dict[str, Any]]:
        return copy.deepcopy(self._blocks)

    def append_block(self, block: Dict[str, Any]) -> None:
        self._blocks.append(copy.deepcopy(block))

    def clear(self) -> None:
        self._blocks.clear()

    def __len__(self) -> int:
        return len(self._blocks)
