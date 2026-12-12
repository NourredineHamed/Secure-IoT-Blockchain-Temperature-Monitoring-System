# iotchain

A lightweight, framework-free, modular blockchain library written in pure Python.
Designed specifically for securing IoT telemetry records, tamper-detection, and pluggable storage.

## Features
- **Zero Web Dependencies**: Pure Python with zero required external dependencies.
- **Pluggable Storage Backends**: In-memory, JSON File, and SQLite with an Abstract Base Class for custom databases.
- **Cryptographic Integrity**: SHA-256 Proof of Work, Merkle Tree hashing, HMAC-SHA256 signature verification.
- **Replay & Tamper Protection**: Monotonic counter checking and deep chain integrity validation.
- **Pluggable Alert Rules**: Threshold and sudden-jump anomaly detection.
- **Generic Data Format**: Accepts arbitrary IoT sensor payloads (temperature, humidity, soil moisture, GPS, energy).

## Installation
```bash
pip install -e .
```

## Quick Start
```python
from iotchain import Blockchain, JsonFileStorage

# Initialize blockchain with difficulty 3 (hash starts with '000') and JSON storage
chain = Blockchain(difficulty=3, storage=JsonFileStorage("chain.json"))

# Add an IoT record
block = chain.add_record(
    data={"device_id": "TEMP-LIVINGROOM", "temperature": 21.5, "humidity": 45.0, "counter": 1},
    source="sensor"
)
print(f"Mined block #{block.index} with hash {block.hash}")

# Validate chain integrity
report = chain.validate()
print("Chain is valid:", report.is_valid)
```
