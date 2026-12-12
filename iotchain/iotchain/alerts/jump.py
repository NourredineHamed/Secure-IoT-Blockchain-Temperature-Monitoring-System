"""
Sudden jump alert rule for detecting abrupt, anomalous fluctuations.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional
from .base import AlertEvent, AlertRuleInterface


class SuddenJumpRule(AlertRuleInterface):
    """
    Triggers an alert when a metric jumps by more than max_delta
    between two consecutive readings from the same device.
    """

    def __init__(
        self,
        metric_name: str = "temperature",
        max_delta: float = 5.0,
        device_id: Optional[str] = None,
        rule_name: Optional[str] = None,
        severity: str = "critical"
    ) -> None:
        self.metric_name = metric_name
        self.max_delta = max_delta
        self.device_id = device_id
        self._name = rule_name or f"SuddenJump_{metric_name}"
        self.severity = severity
        self._last_values: Dict[str, float] = {}

    @property
    def name(self) -> str:
        return self._name

    def reset(self) -> None:
        self._last_values.clear()

    def evaluate(self, block_dict: Dict[str, Any]) -> List[AlertEvent]:
        data = block_dict.get("data", {})
        blk_device = str(data.get("device_id", "UNKNOWN"))
        blk_index = block_dict.get("index", -1)
        blk_timestamp = block_dict.get("timestamp", time.time())

        if self.device_id and self.device_id != blk_device:
            return []

        if self.metric_name not in data:
            return []

        try:
            curr_val = float(data[self.metric_name])
        except (ValueError, TypeError):
            return []

        events: List[AlertEvent] = []

        if blk_device in self._last_values:
            prev_val = self._last_values[blk_device]
            delta = abs(curr_val - prev_val)
            if delta > self.max_delta:
                events.append(AlertEvent(
                    rule_name=self.name,
                    device_id=blk_device,
                    message=f"Sudden {self.metric_name} shift of {delta:.2f} (from {prev_val:.2f} to {curr_val:.2f}) exceeded threshold of {self.max_delta:.2f}",
                    severity=self.severity,
                    timestamp=blk_timestamp,
                    block_index=blk_index,
                    metric_name=self.metric_name,
                    metric_value=curr_val
                ))

        # Update last seen value for this device
        self._last_values[blk_device] = curr_val
        return events
