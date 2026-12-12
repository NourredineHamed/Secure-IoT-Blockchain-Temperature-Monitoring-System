"""
Example 01: Standalone Core Blockchain with CSV File Import
Demonstrates that the 'iotchain' core library runs completely standalone
without FastAPI, MQTT, or any web framework.
"""

import os
from iotchain import Blockchain, CSVTelemetryImporter, JsonFileStorage

def main():
    print("=" * 60)
    print("  Example 01: Standalone Core Blockchain with CSV Import")
    print("=" * 60)

    # 1. Initialize standalone blockchain with JSON file persistence
    storage_file = "standalone_chain.json"
    if os.path.exists(storage_file):
        os.remove(storage_file)

    storage = JsonFileStorage(storage_file)
    chain = Blockchain(difficulty=2, storage=storage)
    print(f"[Core] Genesis block created with hash: {chain[0].hash}")

    # 2. Parse CSV content using standalone parser
    csv_path = os.path.join(os.path.dirname(__file__), "sample_sensor_data.csv")
    with open(csv_path, "r", encoding="utf-8") as f:
        csv_text = f.read()

    importer = CSVTelemetryImporter(default_device_id="CSV-SENSOR-A")
    records = importer.parse_csv(csv_text)
    print(f"[Core] Successfully parsed {len(records)} rows from CSV.")

    # 3. Mine each record into the blockchain
    for rec in records:
        block = chain.add_record(data=rec, source="csv")
        print(f" -> Mined Block #{block.index} | Nonce: {block.nonce} | Hash: {block.hash[:16]}... | Merkle Root: {block.merkle_root[:12]}...")

    # 4. Perform cryptographic validation
    report = chain.validate()
    print("\n[Validation Report]")
    print(f" Total Blocks: {report.total_blocks}")
    print(f" Chain Valid:  {report.is_valid}")
    assert report.is_valid is True, "Chain should be valid!"

    # 5. Simulate malicious tampering to demonstrate detection
    print("\n[Security Test] Tampering with Block #2 data...")
    chain.tamper_block(2, {"temperature": 999.9, "TAMPERED": True})
    
    tamper_report = chain.validate()
    print(f" Chain Valid after tamper: {tamper_report.is_valid}")
    print(f" Detected failure at: Block #{tamper_report.invalid_block_index} ({tamper_report.error_type})")
    print(f" Error detail: {tamper_report.error_message}")

    # Clean up test artifact
    if os.path.exists(storage_file):
        os.remove(storage_file)
    print("\n[Example 01 Finished Successfully]")

if __name__ == "__main__":
    main()
