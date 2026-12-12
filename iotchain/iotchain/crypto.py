"""
Cryptographic functions for HMAC-SHA256 signing and payload canonicalization.
Compatible with standard ESP32 mbedtls HMAC output.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Any, Dict


def compute_hmac_sha256(secret_key: str, message: str) -> str:
    """
    Compute HMAC-SHA256 hex digest for a given message and secret key.
    Produces lowercase 64-char hex string matching ESP32 mbedtls output.
    """
    key_bytes = secret_key.encode("utf-8")
    msg_bytes = message.encode("utf-8")
    return hmac.new(key_bytes, msg_bytes, hashlib.sha256).hexdigest().lower()


def verify_hmac_sha256(secret_key: str, message: str, signature: str) -> bool:
    """
    Constant-time verification of HMAC-SHA256 signature to protect against timing attacks.
    """
    if not signature or not isinstance(signature, str):
        return False
    expected_sig = compute_hmac_sha256(secret_key, message)
    return hmac.compare_digest(expected_sig.strip().lower(), signature.strip().lower())


def build_canonical_payload(data: Dict[str, Any]) -> str:
    """
    Format standard IoT telemetry message into canonical verification string:
    'device_id|temperature|humidity|counter|timestamp'

    Formats floats to consistent decimal precision if they represent temperature/humidity,
    matching Arduino/C++ sprintf / String(val, 2) or raw float representation.
    """
    device_id = str(data.get("device_id", ""))
    
    # Handle temperature formatting
    temp_val = data.get("temperature", "")
    if isinstance(temp_val, float):
        temp_str = f"{temp_val:.2f}".rstrip("0").rstrip(".") if temp_val != 0 else "0"
    else:
        temp_str = str(temp_val)

    # Handle humidity formatting
    hum_val = data.get("humidity", "")
    if isinstance(hum_val, float):
        hum_str = f"{hum_val:.2f}".rstrip("0").rstrip(".") if hum_val != 0 else "0"
    else:
        hum_str = str(hum_val)

    counter = str(data.get("counter", ""))
    timestamp = str(data.get("timestamp", ""))

    return f"{device_id}|{temp_str}|{hum_str}|{counter}|{timestamp}"


def build_canonical_payload_exact(device_id: str, temperature: Any, humidity: Any, counter: Any, timestamp: Any) -> str:
    """
    Exact string concatenation format:
    '{device_id}|{temperature}|{humidity}|{counter}|{timestamp}'
    """
    return f"{device_id}|{temperature}|{humidity}|{counter}|{timestamp}"
