"""
Unit tests for DeviceRegistry and ReadingVerifier.
Verifies rejection of unknown devices, bad signatures, monotonic counter replays, and timestamp skew.
"""

import time
import pytest
from iotchain.crypto import build_canonical_payload_exact, compute_hmac_sha256
from iotchain.registry import MemoryDeviceRegistry
from iotchain.verifier import ReadingVerifier


@pytest.fixture
def test_setup():
    registry = MemoryDeviceRegistry()
    registry.register_device("TEMP-LIVINGROOM", "secret-livingroom-key-99")
    registry.register_device("TEMP-KITCHEN", "secret-kitchen-key-88")
    verifier = ReadingVerifier(registry=registry, max_future_skew_seconds=60, max_past_skew_seconds=3600)
    return registry, verifier


def test_verifier_valid_reading(test_setup):
    _, verifier = test_setup
    now = int(time.time())
    canonical = build_canonical_payload_exact("TEMP-LIVINGROOM", "21.50", "45.00", 1, now)
    sig = compute_hmac_sha256("secret-livingroom-key-99", canonical)

    payload = {
        "device_id": "TEMP-LIVINGROOM",
        "temperature": "21.50",
        "humidity": "45.00",
        "counter": 1,
        "timestamp": now,
        "signature": sig
    }
    result = verifier.verify(payload)
    assert result.is_valid is True
    assert result.error_code is None


def test_verifier_unknown_device(test_setup):
    _, verifier = test_setup
    payload = {
        "device_id": "ROGUE-DEVICE-999",
        "temperature": 20.0,
        "humidity": 50.0,
        "counter": 1,
        "timestamp": int(time.time()),
        "signature": "any-sig"
    }
    result = verifier.verify(payload)
    assert result.is_valid is False
    assert result.error_code == "UNKNOWN_DEVICE"


def test_verifier_bad_signature(test_setup):
    _, verifier = test_setup
    payload = {
        "device_id": "TEMP-LIVINGROOM",
        "temperature": "21.50",
        "humidity": "45.00",
        "counter": 1,
        "timestamp": int(time.time()),
        "signature": "badf00d" * 8
    }
    result = verifier.verify(payload)
    assert result.is_valid is False
    assert result.error_code == "BAD_SIGNATURE"


def test_verifier_replay_attack_rejection(test_setup):
    _, verifier = test_setup
    now = int(time.time())

    # Send counter = 10
    can1 = build_canonical_payload_exact("TEMP-LIVINGROOM", "20.00", "50.00", 10, now)
    sig1 = compute_hmac_sha256("secret-livingroom-key-99", can1)
    res1 = verifier.verify({
        "device_id": "TEMP-LIVINGROOM", "temperature": "20.00", "humidity": "50.00",
        "counter": 10, "timestamp": now, "signature": sig1
    })
    assert res1.is_valid is True

    # Replay attack: send counter = 10 again
    res_replay = verifier.verify({
        "device_id": "TEMP-LIVINGROOM", "temperature": "20.00", "humidity": "50.00",
        "counter": 10, "timestamp": now, "signature": sig1
    })
    assert res_replay.is_valid is False
    assert res_replay.error_code == "REPLAY_ATTACK"

    # Replay attack: send counter = 8 (less than last recorded 10)
    can_old = build_canonical_payload_exact("TEMP-LIVINGROOM", "20.00", "50.00", 8, now)
    sig_old = compute_hmac_sha256("secret-livingroom-key-99", can_old)
    res_old = verifier.verify({
        "device_id": "TEMP-LIVINGROOM", "temperature": "20.00", "humidity": "50.00",
        "counter": 8, "timestamp": now, "signature": sig_old
    })
    assert res_old.is_valid is False
    assert res_old.error_code == "REPLAY_ATTACK"


def test_verifier_future_timestamp_skew(test_setup):
    _, verifier = test_setup
    future_time = int(time.time()) + 1000  # Beyond max_future_skew_seconds=60
    can = build_canonical_payload_exact("TEMP-LIVINGROOM", "20.00", "50.00", 1, future_time)
    sig = compute_hmac_sha256("secret-livingroom-key-99", can)

    res = verifier.verify({
        "device_id": "TEMP-LIVINGROOM", "temperature": "20.00", "humidity": "50.00",
        "counter": 1, "timestamp": future_time, "signature": sig
    })
    assert res.is_valid is False
    assert res.error_code == "TIMESTAMP_FUTURE"
