"""
Unit tests for cryptographic signing and payload canonicalization.
"""

import pytest
from iotchain.crypto import (
    build_canonical_payload,
    build_canonical_payload_exact,
    compute_hmac_sha256,
    verify_hmac_sha256,
)


def test_hmac_sha256_deterministic():
    key = "secret-livingroom-key-99"
    msg = "TEMP-LIVINGROOM|22.50|45.00|1|1700000000"
    sig1 = compute_hmac_sha256(key, msg)
    sig2 = compute_hmac_sha256(key, msg)
    assert sig1 == sig2
    assert len(sig1) == 64
    assert sig1.isalnum()


def test_hmac_sha256_verification_success():
    key = "secret-kitchen-key-88"
    msg = "TEMP-KITCHEN|19.20|55.00|42|1700000100"
    sig = compute_hmac_sha256(key, msg)
    assert verify_hmac_sha256(key, msg, sig) is True


def test_hmac_sha256_wrong_key():
    key1 = "key-alpha"
    key2 = "key-beta"
    msg = "TEST|1.0|2.0|1|12345"
    sig = compute_hmac_sha256(key1, msg)
    assert verify_hmac_sha256(key2, msg, sig) is False


def test_hmac_sha256_tampered_message():
    key = "secret-key"
    msg = "TEMP-LIVINGROOM|20.00|50.00|1|1700000000"
    tampered_msg = "TEMP-LIVINGROOM|35.00|50.00|1|1700000000"
    sig = compute_hmac_sha256(key, msg)
    assert verify_hmac_sha256(key, tampered_msg, sig) is False


def test_canonical_payload_exact():
    payload = build_canonical_payload_exact("DEV-1", "21.50", "48.20", 5, 1700000000)
    assert payload == "DEV-1|21.50|48.20|5|1700000000"
