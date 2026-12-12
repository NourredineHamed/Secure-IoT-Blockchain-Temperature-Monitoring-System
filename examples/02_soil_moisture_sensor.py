"""
Example 02: Generic IoT Telemetry (Agricultural Soil Moisture & pH Sensor)
Proves that 'iotchain' is completely generic and can store arbitrary IoT data models,
not only temperature readings.
"""

from iotchain import (
    AlertEngine,
    Blockchain,
    MemoryStorage,
    ThresholdRule,
)


def main():
    print("=" * 60)
    print("  Example 02: Agricultural Soil Moisture & pH Ledger")
    print("=" * 60)

    # 1. Initialize blockchain in memory with difficulty 2
    chain = Blockchain(difficulty=2, storage=MemoryStorage())

    # 2. Configure domain-specific alerts for agriculture
    alert_engine = AlertEngine()
    # Alert if soil moisture drops below 20% (wilting point)
    alert_engine.add_rule(ThresholdRule(
        metric_name="soil_moisture_pct",
        min_value=20.0,
        rule_name="Drought_Irrigation_Needed",
        severity="critical"
    ))
    # Alert if soil pH is too acidic (< 5.5)
    alert_engine.add_rule(ThresholdRule(
        metric_name="soil_ph",
        min_value=5.5,
        rule_name="Soil_Acidic_Alert",
        severity="warning"
    ))

    # 3. Simulate readings from an Agricultural IoT probe
    telemetry_samples = [
        {"device_id": "FIELD-NORTH-01", "soil_moisture_pct": 34.2, "soil_ph": 6.8, "conductivity_ec": 1.2, "battery_v": 3.65},
        {"device_id": "FIELD-NORTH-01", "soil_moisture_pct": 28.5, "soil_ph": 6.7, "conductivity_ec": 1.25, "battery_v": 3.64},
        {"device_id": "FIELD-NORTH-01", "soil_moisture_pct": 18.2, "soil_ph": 6.5, "conductivity_ec": 1.3, "battery_v": 3.62}, # Will trigger drought alert!
        {"device_id": "GREENHOUSE-02", "soil_moisture_pct": 45.0, "soil_ph": 5.1, "conductivity_ec": 1.4, "battery_v": 3.70},  # Will trigger acid alert!
    ]

    for sample in telemetry_samples:
        block = chain.add_record(data=sample, source="agri_probe")
        print(f"Mined Block #{block.index} for {sample['device_id']}: {sample}")

        # Check domain alerts
        alerts = alert_engine.evaluate_block(block.to_dict())
        for a in alerts:
            print(f"  🚨 [ALERT TRIGGERED] {a.rule_name} on {a.device_id}: {a.message} (severity: {a.severity})")

    # 4. Validate chain integrity
    report = chain.validate()
    print(f"\nLedger validation: Valid={report.is_valid}, Total Blocks={report.total_blocks}")
    print(f"Active Alerts Recorded: {len(alert_engine.alerts_history)}")
    print("Merkle Root of latest block:", chain.merkle_root())
    print("\n[Example 02 Finished Successfully]")


if __name__ == "__main__":
    main()
