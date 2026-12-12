"""
Alert evaluation engine for evaluating registered rules against blockchain blocks.
"""

from __future__ import annotations

from typing import Any, Dict, List
from .base import AlertEvent, AlertRuleInterface


class AlertEngine:
    """
    Coordinates and evaluates an extensible list of alert rules.
    """

    def __init__(self, rules: List[AlertRuleInterface] | None = None) -> None:
        self.rules: List[AlertRuleInterface] = list(rules) if rules else []
        self.alerts_history: List[AlertEvent] = []

    def add_rule(self, rule: AlertRuleInterface) -> None:
        """Add an alert rule to the engine."""
        self.rules.append(rule)

    def evaluate_block(self, block_dict: Dict[str, Any]) -> List[AlertEvent]:
        """Evaluate a block against all rules and return any new alerts."""
        new_alerts: List[AlertEvent] = []
        for rule in self.rules:
            events = rule.evaluate(block_dict)
            new_alerts.extend(events)

        self.alerts_history.extend(new_alerts)
        return new_alerts

    def get_all_alerts(self) -> List[Dict[str, Any]]:
        """Return history of all triggered alerts as dictionaries."""
        return [alert.to_dict() for alert in self.alerts_history]

    def clear(self) -> None:
        """Clear alerts history and reset rules."""
        self.alerts_history.clear()
        for rule in self.rules:
            rule.reset()
