"""
Threshold alert rule for checking minimum and maximum boundary violations.
"""

from __future__ import annotations

import time
from typing import Any, Dict, List, Optional
from .base import AlertEvent, AlertRuleInterface


class ThresholdRule(AlertRuleInterface):
    """
    Triggers an alert when a metric value exceeds max_value or falls below min_value.
    Supports device-specific rules or global rules.
    """

    def __init__(
        self,
        metric_name: str = "temperature",
        min_value: Optional[float] = None,
        max_value: Optional[float] = None,
        device_id: Optional[str] = None,
        rule_name: Optional[str] = None,
        severity: str = "warning"
    ) -> None:
        self.metric_name = metric_name
        self.min_value = min_value
        self.max_value = max_value
        self.device_id = device_id
        self._name = rule_name or f"Threshold_{metric_name}"
        self.severity = severity

    @property
    def name(self) -> str:
        return self._name

    def evaluate(self, block_dict: Dict[str, Any]) -> List[AlertEvent]:
        data = block_dict.get("data", {})
        blk_device = str(data.get("device_id", "UNKNOWN"))
        blk_index = block_dict.get("index", -1)
        blk_timestamp = block_dict.get("timestamp", time.time())

        # If rule is targeted to a specific device, ignore other devices
        if self.device_id and self.device_id != blk_device:
            return []

        if self.metric_name not in data:
            return []

        try:
            val = float(data[self.metric_name])
        except (ValueError, TypeError):
            return []

        events: List[AlertEvent] = []

        if self.max_value is not None and val > self.max_value:
            events.append(AlertEvent(
                rule_name=self.name,
                device_id=blk_device,
                message=f"{self.metric_name.title()} {val:.2f} exceeded maximum threshold of {self.max_value:.2f}",
                severity=self.severity,
                timestamp=blk_timestamp,
                block_index=blk_index,
                metric_name=self.metric_name,
                metric_value=val
            ))

        if self.min_value is not None and val < self.min_value:
            events.append(AlertEvent(
                rule_name=self.name,
                device_id=blk_device,
                message=f"{self.metric_name.title()} {val:.2f} fell below minimum threshold of {self.min_value:.2f}",
                severity=self.severity,
                timestamp=blk_timestamp,
                block_index=blk_index,
                metric_name=self.metric_name,
                metric_value=val
            ))

        return events
