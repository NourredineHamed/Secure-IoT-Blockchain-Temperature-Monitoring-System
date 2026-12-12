"""
Unit tests for pluggable alert rules: ThresholdRule, SuddenJumpRule, AlertEngine.
"""

import pytest
from iotchain.alerts import AlertEngine, SuddenJumpRule, ThresholdRule


def test_threshold_rule_triggers_high():
    rule = ThresholdRule(metric_name="temperature", max_value=30.0, severity="warning")
    block_normal = {"index": 1, "timestamp": 100, "data": {"device_id": "D1", "temperature": 25.0}}
    assert len(rule.evaluate(block_normal)) == 0

    block_high = {"index": 2, "timestamp": 105, "data": {"device_id": "D1", "temperature": 32.5}}
    events = rule.evaluate(block_high)
    assert len(events) == 1
    assert events[0].severity == "warning"
    assert "exceeded maximum" in events[0].message


def test_threshold_rule_triggers_low():
    rule = ThresholdRule(metric_name="temperature", min_value=2.0, device_id="TEMP-FRIDGE", severity="critical")
    # Low temp from wrong device should be ignored if device_id specified
    block_other = {"index": 1, "timestamp": 100, "data": {"device_id": "TEMP-LIVINGROOM", "temperature": 1.0}}
    assert len(rule.evaluate(block_other)) == 0

    # Fridge freezing
    block_fridge = {"index": 2, "timestamp": 105, "data": {"device_id": "TEMP-FRIDGE", "temperature": 0.5}}
    events = rule.evaluate(block_fridge)
    assert len(events) == 1
    assert events[0].severity == "critical"
    assert "fell below minimum" in events[0].message


def test_sudden_jump_rule():
    rule = SuddenJumpRule(metric_name="temperature", max_delta=5.0, severity="critical")

    # First reading: establishes baseline
    b1 = {"index": 1, "timestamp": 100, "data": {"device_id": "KITCHEN", "temperature": 22.0}}
    assert len(rule.evaluate(b1)) == 0

    # Slight change: 24.0 (delta = 2.0 <= 5.0)
    b2 = {"index": 2, "timestamp": 105, "data": {"device_id": "KITCHEN", "temperature": 24.0}}
    assert len(rule.evaluate(b2)) == 0

    # Sudden jump: 31.0 (delta = 7.0 > 5.0) -> Alert!
    b3 = {"index": 3, "timestamp": 110, "data": {"device_id": "KITCHEN", "temperature": 31.0}}
    events = rule.evaluate(b3)
    assert len(events) == 1
    assert events[0].severity == "critical"
    assert "Sudden temperature shift" in events[0].message


def test_alert_engine_aggregation():
    engine = AlertEngine()
    engine.add_rule(ThresholdRule(metric_name="temperature", max_value=30.0))
    engine.add_rule(SuddenJumpRule(metric_name="temperature", max_delta=5.0))

    b1 = {"index": 1, "timestamp": 100, "data": {"device_id": "D1", "temperature": 20.0}}
    engine.evaluate_block(b1)

    # Reading jumps from 20.0 to 35.0 (triggers both threshold and jump rules)
    b2 = {"index": 2, "timestamp": 105, "data": {"device_id": "D1", "temperature": 35.0}}
    new_alerts = engine.evaluate_block(b2)
    assert len(new_alerts) == 2
    assert len(engine.get_all_alerts()) == 2
