"""
Telemetry verification layer ensuring device authentication, HMAC integrity,
monotonic counter replay protection, and timestamp sanity checks.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple

from .crypto import build_canonical_payload_exact, verify_hmac_sha256
from .registry import DeviceRegistryInterface


@dataclass
class VerificationResult:
    """Outcome of verifying an incoming IoT telemetry message."""
    is_valid: bool
    error_code: Optional[str] = None   # e.g., "UNKNOWN_DEVICE", "BAD_SIGNATURE", "REPLAY_ATTACK", "TIMESTAMP_SKEW"
    reason: Optional[str] = None
    device_id: Optional[str] = None
    counter: Optional[int] = None
    timestamp: Optional[float] = None


@dataclass
class RejectedEvent:
    """Represents a logged rejected message for audit and dashboard monitoring."""
    device_id: str
    reason: str
    error_code: str
    timestamp: float
    raw_payload: Dict[str, Any]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "device_id": self.device_id,
            "reason": self.reason,
            "error_code": self.error_code,
            "timestamp": self.timestamp,
            "raw_payload": self.raw_payload
        }


class ReadingVerifier:
    """
    Validates IoT readings against device registry and stateful counter tracking.
    Protects the blockchain from unauthorized, tampered, or replayed data.
    """

    def __init__(
        self,
        registry: DeviceRegistryInterface,
        max_future_skew_seconds: float = 300.0,
        max_past_skew_seconds: float = 86400.0 * 365,
    ) -> None:
        self.registry = registry
        self.max_future_skew_seconds = max_future_skew_seconds
        self.max_past_skew_seconds = max_past_skew_seconds
        # In-memory replay protection tracking: device_id -> last_valid_counter
        self.last_counters: Dict[str, int] = {}
        # History of rejected events
        self.rejected_history: List[RejectedEvent] = []

    def verify(self, payload: Dict[str, Any]) -> VerificationResult:
        """
        Verify incoming reading payload.
        Expected format:
        {
            "device_id": str,
            "temperature": float | int | str,
            "humidity": float | int | str,
            "counter": int,
            "timestamp": int | float,
            "signature": str
        }
        """
        now = time.time()

        # 1. Check required fields
        device_id = payload.get("device_id")
        if not device_id or not isinstance(device_id, str):
            res = VerificationResult(
                is_valid=False,
                error_code="MISSING_DEVICE_ID",
                reason="Payload missing or invalid 'device_id'",
                device_id="UNKNOWN"
            )
            self._record_rejection(res, payload, now)
            return res

        counter_val = payload.get("counter")
        if counter_val is None:
            res = VerificationResult(
                is_valid=False,
                error_code="MISSING_COUNTER",
                reason="Payload missing 'counter'",
                device_id=device_id
            )
            self._record_rejection(res, payload, now)
            return res

        try:
            counter = int(counter_val)
        except (ValueError, TypeError):
            res = VerificationResult(
                is_valid=False,
                error_code="INVALID_COUNTER",
                reason=f"Invalid counter value: {counter_val}",
                device_id=device_id
            )
            self._record_rejection(res, payload, now)
            return res

        timestamp_val = payload.get("timestamp")
        if timestamp_val is None:
            res = VerificationResult(
                is_valid=False,
                error_code="MISSING_TIMESTAMP",
                reason="Payload missing 'timestamp'",
                device_id=device_id,
                counter=counter
            )
            self._record_rejection(res, payload, now)
            return res

        try:
            ts = float(timestamp_val)
        except (ValueError, TypeError):
            res = VerificationResult(
                is_valid=False,
                error_code="INVALID_TIMESTAMP",
                reason=f"Invalid timestamp value: {timestamp_val}",
                device_id=device_id,
                counter=counter
            )
            self._record_rejection(res, payload, now)
            return res

        signature = payload.get("signature")
        if not signature or not isinstance(signature, str):
            res = VerificationResult(
                is_valid=False,
                error_code="MISSING_SIGNATURE",
                reason="Payload missing or empty 'signature'",
                device_id=device_id,
                counter=counter,
                timestamp=ts
            )
            self._record_rejection(res, payload, now)
            return res

        # 2. Check Device Existence in Registry
        secret_key = self.registry.get_secret_key(device_id)
        if not secret_key:
            res = VerificationResult(
                is_valid=False,
                error_code="UNKNOWN_DEVICE",
                reason=f"Device '{device_id}' is not registered in the system",
                device_id=device_id,
                counter=counter,
                timestamp=ts
            )
            self._record_rejection(res, payload, now)
            return res

        # 3. Check Monotonic Counter (Replay Attack Prevention)
        last_counter = self.last_counters.get(device_id)
        if last_counter is not None and counter <= last_counter:
            res = VerificationResult(
                is_valid=False,
                error_code="REPLAY_ATTACK",
                reason=f"Replay detected: received counter {counter} <= last recorded counter {last_counter}",
                device_id=device_id,
                counter=counter,
                timestamp=ts
            )
            self._record_rejection(res, payload, now)
            return res

        # 4. Check Timestamp Sanity
        if ts > (now + self.max_future_skew_seconds):
            res = VerificationResult(
                is_valid=False,
                error_code="TIMESTAMP_FUTURE",
                reason=f"Timestamp {ts} is too far in the future (server now: {now:.1f})",
                device_id=device_id,
                counter=counter,
                timestamp=ts
            )
            self._record_rejection(res, payload, now)
            return res

        if (now - ts) > self.max_past_skew_seconds:
            res = VerificationResult(
                is_valid=False,
                error_code="TIMESTAMP_EXPIRED",
                reason=f"Timestamp {ts} is older than allowed maximum past skew",
                device_id=device_id,
                counter=counter,
                timestamp=ts
            )
            self._record_rejection(res, payload, now)
            return res

        # 5. Verify HMAC-SHA256 Signature
        # Standard canonical payload: device_id|temperature|humidity|counter|timestamp
        temp = payload.get("temperature", "")
        hum = payload.get("humidity", "")
        canonical_msg = build_canonical_payload_exact(device_id, temp, hum, counter, int(ts) if float(ts).is_integer() else ts)
        
        # Verify against secret key
        is_valid_sig = verify_hmac_sha256(secret_key, canonical_msg, signature)
        
        # If not matching, also try with float representation if timestamp was int
        if not is_valid_sig:
            alt_msg = f"{device_id}|{temp}|{hum}|{counter}|{timestamp_val}"
            is_valid_sig = verify_hmac_sha256(secret_key, alt_msg, signature)

        if not is_valid_sig:
            res = VerificationResult(
                is_valid=False,
                error_code="BAD_SIGNATURE",
                reason=f"Cryptographic HMAC signature mismatch for device '{device_id}'",
                device_id=device_id,
                counter=counter,
                timestamp=ts
            )
            self._record_rejection(res, payload, now)
            return res

        # All checks passed! Update monotonic counter state
        self.last_counters[device_id] = counter
        return VerificationResult(
            is_valid=True,
            device_id=device_id,
            counter=counter,
            timestamp=ts
        )

    def _record_rejection(self, res: VerificationResult, payload: Dict[str, Any], ts: float) -> None:
        event = RejectedEvent(
            device_id=res.device_id or "UNKNOWN",
            reason=res.reason or "Unknown rejection",
            error_code=res.error_code or "REJECTED",
            timestamp=ts,
            raw_payload=payload
        )
        self.rejected_history.append(event)
        # Cap rejection history to prevent memory explosion in long runs
        if len(self.rejected_history) > 500:
            self.rejected_history.pop(0)

    def get_rejected_events(self) -> List[Dict[str, Any]]:
        """Return list of rejected event logs."""
        return [e.to_dict() for e in self.rejected_history]

    def reset(self) -> None:
        """Reset verifier state."""
        self.last_counters.clear()
        self.rejected_history.clear()
