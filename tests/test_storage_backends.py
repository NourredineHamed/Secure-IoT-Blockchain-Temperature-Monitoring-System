"""
Unit tests for storage backends: MemoryStorage, JsonFileStorage, SQLiteStorage.
"""

import os
import pytest
from iotchain.storage import JsonFileStorage, MemoryStorage, SQLiteStorage


@pytest.fixture
def sample_blocks():
    return [
        {
            "index": 0,
            "timestamp": 1700000000.0,
            "data": {"device_id": "SYSTEM", "msg": "Genesis"},
            "previous_hash": "0" * 64,
            "nonce": 42,
            "hash": "000abc1234567890",
            "merkle_root": "1111222233334444",
            "source": "genesis",
            "mining_duration_ms": 1.2
        },
        {
            "index": 1,
            "timestamp": 1700000005.0,
            "data": {"device_id": "TEMP-1", "temperature": 21.5},
            "previous_hash": "000abc1234567890",
            "nonce": 88,
            "hash": "000def9876543210",
            "merkle_root": "5555666677778888",
            "source": "sensor",
            "mining_duration_ms": 2.5
        }
    ]


def test_memory_storage(sample_blocks):
    storage = MemoryStorage()
    assert len(storage.load_chain()) == 0

    storage.save_chain(sample_blocks)
    loaded = storage.load_chain()
    assert len(loaded) == 2
    assert loaded[0]["index"] == 0
    assert loaded[1]["data"]["temperature"] == 21.5

    # Append
    storage.append_block({"index": 2, "timestamp": 1700000010.0, "data": {}, "previous_hash": "", "nonce": 0, "hash": "000"})
    assert len(storage.load_chain()) == 3

    storage.clear()
    assert len(storage.load_chain()) == 0


def test_json_file_storage(tmp_path, sample_blocks):
    file_path = str(tmp_path / "test_chain.json")
    storage = JsonFileStorage(file_path)

    assert len(storage.load_chain()) == 0
    storage.save_chain(sample_blocks)

    loaded = storage.load_chain()
    assert len(loaded) == 2
    assert loaded[1]["hash"] == "000def9876543210"

    # Append
    storage.append_block({"index": 2, "timestamp": 1700000010.0, "data": {"device_id": "TEMP-2"}, "previous_hash": "000def9876543210", "nonce": 12, "hash": "000fff"})
    assert len(storage.load_chain()) == 3

    storage.clear()
    assert len(storage.load_chain()) == 0


def test_sqlite_storage(tmp_path, sample_blocks):
    db_path = str(tmp_path / "test_chain.sqlite3")
    storage = SQLiteStorage(db_path)

    assert len(storage.load_chain()) == 0
    storage.save_chain(sample_blocks)

    loaded = storage.load_chain()
    assert len(loaded) == 2
    assert loaded[0]["index"] == 0
    assert loaded[1]["data"]["temperature"] == 21.5

    # Append
    storage.append_block({
        "index": 2,
        "timestamp": 1700000010.0,
        "data": {"device_id": "SQLITE-TEST"},
        "previous_hash": "000def9876543210",
        "nonce": 99,
        "hash": "000sqlitehash",
        "merkle_root": "root",
        "source": "sensor",
        "mining_duration_ms": 1.0
    })
    assert len(storage.load_chain()) == 3

    storage.clear()
    assert len(storage.load_chain()) == 0
