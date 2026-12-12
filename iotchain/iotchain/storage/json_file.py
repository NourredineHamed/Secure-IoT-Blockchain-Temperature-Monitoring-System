"""
JSON file storage backend for persisting blockchain data to disk.
"""

from __future__ import annotations

import json
import os
import tempfile
from typing import Any, Dict, List
from .base import StorageInterface


class JsonFileStorage(StorageInterface):
    """
    Persists blocks to a human-readable JSON file on disk.
    Uses atomic write via temporary file to prevent corruption on unexpected termination.
    """

    def __init__(self, file_path: str = "chain.json") -> None:
        self.file_path = os.path.abspath(file_path)
        # Ensure parent directory exists
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)

    def save_chain(self, blocks: List[Dict[str, Any]]) -> None:
        dir_name = os.path.dirname(self.file_path)
        # Write to temp file then atomic rename/replace
        with tempfile.NamedTemporaryFile("w", dir=dir_name, delete=False, encoding="utf-8") as tf:
            json.dump(blocks, tf, indent=2, ensure_ascii=False)
            temp_path = tf.name

        # On Windows, replace will atomically overwrite the destination
        os.replace(temp_path, self.file_path)

    def load_chain(self) -> List[Dict[str, Any]]:
        if not os.path.exists(self.file_path):
            return []
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if not content:
                    return []
                data = json.loads(content)
                if isinstance(data, list):
                    return data
                return []
        except (json.JSONDecodeError, OSError):
            return []

    def append_block(self, block: Dict[str, Any]) -> None:
        blocks = self.load_chain()
        blocks.append(block)
        self.save_chain(blocks)

    def clear(self) -> None:
        if os.path.exists(self.file_path):
            os.remove(self.file_path)
