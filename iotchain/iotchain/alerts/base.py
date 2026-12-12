"""
Abstract base classes and data models for pluggable blockchain telemetry alerts.
"""

from __future__ import annotations

import time
from abc import ABC, abstractmethod
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional


@dataclass
class AlertEvent:
    """Represents an anomaly or rule trigger associated with an IoT block."""
    rule_name: str
    device_id: str
    message: str
    severity: str  # "info", "warning", "critical"
    timestamp: float
    block_index: int
    metric_name: str
    metric_value: Any

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class AlertRuleInterface(ABC):
    """
    Abstract interface for alert rules.
    Allows users to write custom domain-specific anomaly rules easily.
    """

    @property
    @abstractmethod
    def name(self) -> str:
        """Name of the alert rule."""
        pass

    @abstractmethod
    def evaluate(self, block_dict: Dict[str, Any]) -> List[AlertEvent]:
        """
        Evaluate a newly mined block against the rule.
        Returns a list of AlertEvents if triggered, empty list otherwise.
        """
        pass

    def reset(self) -> None:
        """Reset any stateful tracking (optional)."""
        pass
