"""
fake_device.py - Pure-Python IoT Sensor Simulator
Publishes HMAC-signed telemetry packets to HiveMQ MQTT broker.
Can simulate normal sensor behavior, as well as adversarial attacks:
- Invalid HMAC signature (--tamper-sig)
- Replay attack (--replay)
- Unregistered rogue device (--unknown-device)
- High temperature threshold violation (--extreme-temp)
- Sudden temperature jump anomaly (--jump-temp)
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
import paho.mqtt.client as mqtt

# Import cryptographic signing from iotchain
try:
    from iotchain.crypto import build_canonical_payload_exact, compute_hmac_sha256
except ImportError:
    # Standalone fallback if package not installed
    import hashlib
    import hmac

    def compute_hmac_sha256(secret_key: str, message: str) -> str:
        return hmac.new(secret_key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256).hexdigest().lower()

    def build_canonical_payload_exact(device_id: str, temperature: Any, humidity: Any, counter: Any, timestamp: Any) -> str:
        return f"{device_id}|{temperature}|{humidity}|{counter}|{timestamp}"


DEFAULT_KEYS = {
    "TEMP-LIVINGROOM": "secret-livingroom-key-99",
    "TEMP-KITCHEN": "secret-kitchen-key-88",
    "TEMP-FRIDGE": "secret-fridge-key-77",
    "SIMULATOR-01": "secret-sim-key-12345",
}


def main() -> None:
    parser = argparse.ArgumentParser(description="Simulate an ESP32 sensor publishing signed readings over MQTT.")
    parser.add_argument("--device-id", default="TEMP-LIVINGROOM", help="Device identifier (default: TEMP-LIVINGROOM)")
    parser.add_argument("--secret-key", default=None, help="Secret HMAC key (defaults to standard demo key for device)")
    parser.add_argument("--broker", default="broker.hivemq.com", help="MQTT Broker host (default: broker.hivemq.com)")
    parser.add_argument("--port", type=int, default=1883, help="MQTT Broker port (default: 1883)")
    parser.add_argument("--topic", default="iotchain-proj2026/readings", help="MQTT Topic")
    parser.add_argument("--count", type=int, default=5, help="Number of messages to publish (0 for infinite)")
    parser.add_argument("--interval", type=float, default=2.0, help="Seconds between messages")
    parser.add_argument("--temp", type=float, default=22.5, help="Base temperature in Celsius")
    parser.add_argument("--hum", type=float, default=45.0, help="Base humidity in percent")

    # Attack simulation flags
    parser.add_argument("--tamper-sig", action="store_true", help="Send an invalid HMAC signature to test rejection")
    parser.add_argument("--replay", action="store_true", help="Replay an old counter value to test replay attack rejection")
    parser.add_argument("--unknown-device", action="store_true", help="Use an unregistered device ID to test authorization rejection")
    parser.add_argument("--extreme-temp", action="store_true", help="Send temperature above 35°C to trigger threshold alert")
    parser.add_argument("--jump-temp", action="store_true", help="Send a 12°C sudden jump to trigger jump alert")

    args = parser.parse_args()

    device_id = "ROGUE-DEVICE-666" if args.unknown_device else args.device_id
    secret_key = args.secret_key or DEFAULT_KEYS.get(device_id, "default-secret-key")

    print("=" * 60)
    print("  IoT Sensor Simulator (Python)")
    print(f"  Device ID:  {device_id}")
    print(f"  Broker:     {args.broker}:{args.port}")
    print(f"  Topic:      {args.topic}")
    print(f"  Attacks:    tamper_sig={args.tamper_sig}, replay={args.replay}, unknown={args.unknown_device}")
    print("=" * 60)

    # Initialize MQTT client
    try:
        from paho.mqtt.enums import CallbackAPIVersion
        client = mqtt.Client(CallbackAPIVersion.VERSION2, client_id=f"sim-{device_id}-{int(time.time())}")
    except Exception:
        client = mqtt.Client(client_id=f"sim-{device_id}-{int(time.time())}")

    print(f"Connecting to MQTT broker {args.broker}...")
    client.connect(args.broker, args.port, 60)
    client.loop_start()
    time.sleep(1.0)

    counter = 100 if args.replay else 1
    current_temp = args.temp
    current_hum = args.hum

    sent = 0
    try:
        while True:
            sent += 1
            if args.replay and sent > 1:
                # Deliberately repeat previous counter or lower counter
                counter = 50

            ts = int(time.time())

            if args.extreme_temp:
                current_temp = 38.5
            elif args.jump_temp and sent == 2:
                current_temp += 12.0
            else:
                current_temp = round(current_temp + random.uniform(-0.3, 0.3), 2)
                current_hum = round(current_hum + random.uniform(-0.5, 0.5), 2)

            # Canonical representation format
            canonical = build_canonical_payload_exact(device_id, f"{current_temp:.2f}", f"{current_hum:.2f}", counter, ts)

            # Cryptographic signature
            if args.tamper_sig:
                signature = "deadbeef" * 8  # Forged signature
            else:
                signature = compute_hmac_sha256(secret_key, canonical)

            payload = {
                "device_id": device_id,
                "temperature": current_temp,
                "humidity": current_hum,
                "counter": counter,
                "timestamp": ts,
                "signature": signature
            }

            payload_str = json.dumps(payload)
            print(f"[{sent}] Publishing reading: counter={counter}, temp={current_temp}°C, hum={current_hum}%, sig={signature[:12]}...")
            client.publish(args.topic, payload_str)

            if not args.replay:
                counter += 1

            if args.count > 0 and sent >= args.count:
                break

            time.sleep(args.interval)

    except KeyboardInterrupt:
        print("\nSimulator interrupted by user.")
    finally:
        client.loop_stop()
        client.disconnect()
        print("Simulator finished.")


if __name__ == "__main__":
    main()
