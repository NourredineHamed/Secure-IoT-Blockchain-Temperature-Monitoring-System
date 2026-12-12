"""
SQLite database storage backend for robust, structured persistence.
Uses Python's standard library sqlite3 (zero external dependencies).
"""

from __future__ import annotations

import json
import os
import sqlite3
from typing import Any, Dict, List
from .base import StorageInterface


class SQLiteStorage(StorageInterface):
    """
    Persists blocks into an SQLite relational table.
    Enables indexing, fast queries, and ACID transactional reliability.
    """

    def __init__(self, db_path: str = "chain.sqlite3") -> None:
        self.db_path = os.path.abspath(db_path)
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._init_db()

    def _get_connection(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path, timeout=10.0)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._get_connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS blocks (
                    block_index INTEGER PRIMARY KEY,
                    timestamp REAL NOT NULL,
                    data_json TEXT NOT NULL,
                    previous_hash TEXT NOT NULL,
                    nonce INTEGER NOT NULL,
                    hash TEXT NOT NULL,
                    merkle_root TEXT NOT NULL,
                    source TEXT NOT NULL,
                    mining_duration_ms REAL DEFAULT 0.0
                )
            """)
            conn.commit()

    def save_chain(self, blocks: List[Dict[str, Any]]) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM blocks")
            for b in blocks:
                data_json = json.dumps(b.get("data", {}), sort_keys=True)
                conn.execute("""
                    INSERT INTO blocks (
                        block_index, timestamp, data_json, previous_hash, nonce,
                        hash, merkle_root, source, mining_duration_ms
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    b["index"],
                    b["timestamp"],
                    data_json,
                    b["previous_hash"],
                    b["nonce"],
                    b["hash"],
                    b.get("merkle_root", ""),
                    b.get("source", "sensor"),
                    b.get("mining_duration_ms", 0.0)
                ))
            conn.commit()

    def load_chain(self) -> List[Dict[str, Any]]:
        with self._get_connection() as conn:
            cursor = conn.execute("SELECT * FROM blocks ORDER BY block_index ASC")
            rows = cursor.fetchall()
            chain: List[Dict[str, Any]] = []
            for r in rows:
                try:
                    data = json.loads(r["data_json"])
                except Exception:
                    data = {}
                chain.append({
                    "index": r["block_index"],
                    "timestamp": r["timestamp"],
                    "data": data,
                    "previous_hash": r["previous_hash"],
                    "nonce": r["nonce"],
                    "hash": r["hash"],
                    "merkle_root": r["merkle_root"],
                    "source": r["source"],
                    "mining_duration_ms": r["mining_duration_ms"]
                })
            return chain

    def append_block(self, block: Dict[str, Any]) -> None:
        with self._get_connection() as conn:
            data_json = json.dumps(block.get("data", {}), sort_keys=True)
            conn.execute("""
                INSERT OR REPLACE INTO blocks (
                    block_index, timestamp, data_json, previous_hash, nonce,
                    hash, merkle_root, source, mining_duration_ms
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                block["index"],
                block["timestamp"],
                data_json,
                block["previous_hash"],
                block["nonce"],
                block["hash"],
                block.get("merkle_root", ""),
                block.get("source", "sensor"),
                block.get("mining_duration_ms", 0.0)
            ))
            conn.commit()

    def clear(self) -> None:
        with self._get_connection() as conn:
            conn.execute("DELETE FROM blocks")
            conn.commit()
