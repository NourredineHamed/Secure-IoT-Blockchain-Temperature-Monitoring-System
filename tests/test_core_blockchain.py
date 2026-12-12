"""
Unit tests for Blockchain core: mining, Proof of Work, validation, tampering, and repair.
Runs standalone with zero web dependencies.
"""

import pytest
from iotchain import Blockchain, MemoryStorage


def test_blockchain_genesis_creation():
    chain = Blockchain(difficulty=2, storage=MemoryStorage())
    assert len(chain) == 1
    genesis = chain[0]
    assert genesis.index == 0
    assert genesis.previous_hash == "0" * 64
    assert genesis.hash.startswith("00")
    assert genesis.source == "genesis"


def test_blockchain_add_record_and_pow():
    chain = Blockchain(difficulty=2, storage=MemoryStorage())
    b1 = chain.add_record({"device_id": "DEV-01", "temperature": 21.5}, source="sensor")
    assert b1.index == 1
    assert b1.previous_hash == chain[0].hash
    assert b1.hash.startswith("00")
    assert b1.nonce >= 0
    assert b1.mining_duration_ms >= 0


def test_blockchain_validation_success():
    chain = Blockchain(difficulty=2, storage=MemoryStorage())
    chain.add_record({"device_id": "DEV-01", "temperature": 21.5})
    chain.add_record({"device_id": "DEV-02", "temperature": 22.0})
    chain.add_record({"device_id": "DEV-03", "temperature": 23.5})

    report = chain.validate()
    assert report.is_valid is True
    assert report.total_blocks == 4
    assert report.invalid_block_index is None


def test_blockchain_tamper_detection():
    chain = Blockchain(difficulty=2, storage=MemoryStorage())
    chain.add_record({"device_id": "DEV-01", "temperature": 20.0})
    chain.add_record({"device_id": "DEV-02", "temperature": 22.0})

    # Legitimate before tamper
    assert chain.validate().is_valid is True

    # Tamper block #1
    tampered = chain.tamper_block(1, {"device_id": "DEV-01", "temperature": 99.9})
    assert tampered is True

    # Validate again: must detect tampering
    report = chain.validate()
    assert report.is_valid is False
    assert report.invalid_block_index == 1
    assert report.error_type == "HASH_MISMATCH"


def test_blockchain_repair_chain():
    chain = Blockchain(difficulty=2, storage=MemoryStorage())
    chain.add_record({"device_id": "DEV-01", "temperature": 20.0})
    chain.add_record({"device_id": "DEV-02", "temperature": 22.0})

    # Tamper block #1
    chain.tamper_block(1, {"device_id": "DEV-01", "temperature": 99.9})
    assert chain.validate().is_valid is False

    # Repair chain from block 1
    repair_info = chain.repair_chain(from_index=1, new_difficulty=2)
    assert repair_info["success"] is True
    assert repair_info["repaired_blocks"] == 2
    assert repair_info["total_nonces"] > 0

    # Chain must now be valid again!
    assert chain.validate().is_valid is True
