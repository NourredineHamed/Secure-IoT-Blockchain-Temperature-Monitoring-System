"""
Example 03: Interacting with the IoT Blockchain Backend via Python REST Client
Demonstrates how external services and third-party applications integrate with the API.
"""

import sys
from iotchain.client import IoTChainClient


def main():
    print("=" * 60)
    print("  Example 03: IoT Blockchain REST API Client")
    print("=" * 60)

    client = IoTChainClient(base_url="http://localhost:8000")

    try:
        # 1. Fetch current blockchain
        print("[1] Fetching blockchain ledger from API...")
        chain = client.get_chain()
        print(f" -> Current Chain Length: {len(chain)} block(s)")

        # 2. Cryptographic audit
        print("\n[2] Requesting server-side cryptographic audit...")
        report = client.validate_chain()
        print(f" -> Validation Report: is_valid={report.get('is_valid')}, total_blocks={report.get('total_blocks')}")

        # 3. Query registered devices
        print("\n[3] Querying registered IoT devices...")
        dev_res = client.get_devices()
        print(f" -> Registered Devices Count: {dev_res.get('total_devices')}")
        for dev in dev_res.get("devices", [])[:3]:
            print(f"    • {dev.get('device_id')} (Online: {dev.get('is_online')})")

        # 4. Upload sample CSV string
        print("\n[4] Uploading raw CSV data via client...")
        csv_sample = "timestamp,temperature,humidity,counter\n1700000001,23.4,46.1,1\n1700000002,23.8,45.8,2"
        import_res = client.import_csv(csv_sample, device_id="CLIENT-TEST-01")
        print(f" -> Import response: {import_res}")

        # 5. Fetch updated chain
        updated_chain = client.get_chain()
        print(f" -> Chain length after import: {len(updated_chain)} block(s)")

        # 6. Retrieve active alerts
        print("\n[5] Fetching alerts...")
        alerts = client.get_alerts()
        print(f" -> Total alerts: {len(alerts)}")

        print("\n[Example 03 Finished Successfully]")

    except Exception as e:
        print(f"\n[Note] Could not connect to backend server at http://localhost:8000 ({e}).")
        print("Please ensure the backend is running before testing live REST calls: python backend/run_backend.py")


if __name__ == "__main__":
    main()
