# Secure IoT Temperature Monitoring with Blockchain

A modular, full-stack IoT telemetry platform that authenticates sensor readings using HMAC-SHA256, guards against replay attacks, and stores verified measurements in a Proof-of-Work blockchain with Merkle tree verification, real-time WebSocket monitoring, and tamper-protected CSV/JSON export.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110+-009688.svg)](https://fastapi.tiangolo.com/)
[![Tests](https://img.shields.io/badge/Tests-44%20Passed-brightgreen.svg)](#running-tests)

---

## Problem & Solution

**The Problem:** Standard IoT telemetry pipelines often transmit sensor data over unauthenticated channels into mutable databases. If a payload is intercepted, spoofed, replayed, or silently altered in storage, there is no cryptographic way to detect the tampering.

**The Solution:** This project implements an end-to-end verifiable pipeline:
1. **Device-Level Authentication:** ESP32 sensors sign every reading with `HMAC-SHA256` and a strictly increasing sequence counter.
2. **Ingestion Verification:** The backend validates the device identity, signature, counter (blocking replay attacks), and timestamp skew before accepting any data.
3. **Immutable Ledger:** Accepted readings are mined into a SHA-256 Proof-of-Work blockchain with Merkle roots and persisted via pluggable storage backends (`SQLite`, `JSON`, or `In-Memory`).
4. **Live Auditing & Recovery:** A real-time dashboard visualizes telemetry, fires configurable alerts, demonstrates tamper detection and repair costs, and blocks CSV exports if chain integrity fails.

---

## Main Features

- **Reusable Core Package (`iotchain`):** Framework-free, installable Python library (`pip install -e iotchain/`) with zero web dependencies. Supports arbitrary JSON/dict telemetry (not limited to temperature).
- **Cryptographic Security:** HMAC-SHA256 payload signing, monotonic counter replay protection, and timestamp skew validation.
- **Proof-of-Work & Merkle Trees:** Configurable mining difficulty, full chain validation pinpointing exact invalid blocks, and Merkle root computation.
- **CSV Import & Tamper-Protected CSV Export:**
  - Import historical sensor CSVs (auto-detects delimiters `,` / `;` and European decimal commas).
  - Export verified sensor readings to `recovered_sensor_data.csv`—automatically blocked (HTTP 409) if any block in the chain has been tampered with.
- **Pluggable Alert Engine:** Built-in `ThresholdRule` and `SuddenJumpRule`, extensible via a clean `AlertRule` interface.
- **Interactive Web Dashboard:** Plain HTML/CSS/JS (no build step) with live WebSocket updates, multi-device charts, search/filtering, attack/repair simulation, and a 3-node Byzantine consensus demo.
- **ESP32 Firmware & Wokwi Simulation:** Reusable Arduino/PlatformIO library (`firmware-lib/`) and a ready-to-run Wokwi ESP32 + DHT22 simulation (`wokwi-sensors/`).

---

## Screenshots

> *Add screenshots or GIFs of your running dashboard here before publishing.*

| Live Dashboard & Chart | Attack Simulation & Tamper Detection |
|---|---|
| `![Dashboard Overview](docs/screenshots/dashboard.png)` *(placeholder)* | `![Tamper Detection](docs/screenshots/tamper_demo.png)` *(placeholder)* |

---

## Technologies & Tools

- **Core & Backend:** Python 3.11+, FastAPI, Uvicorn, Pydantic, Paho-MQTT, PyYAML, SQLite3
- **Frontend:** HTML5, CSS3, Vanilla JavaScript, WebSockets, HTML5 Canvas
- **IoT & Firmware:** C++ (Arduino / PlatformIO), ESP32, DHT22, `mbedtls` (HMAC-SHA256), `PubSubClient`, Wokwi Simulator
- **Testing & Tooling:** `pytest`, `uv` / `pip`

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  [6] FIRMWARE         ESP32 + DHT22 (Wokwi / Real Hardware)                 │
│       firmware-lib/   Signs JSON with HMAC-SHA256 -> MQTT (broker.hivemq.com)│
├─────────────────────────────────────────────────────────────────────────────┤
│  [5] DASHBOARD        frontend/ (HTML/CSS/JS, no build step)                │
│                       Live WebSocket updates, charts, CSV import/export     │
├─────────────────────────────────────────────────────────────────────────────┤
│  [4] API LAYER        backend/app.py (FastAPI, /api/v1/...)                 │
│                       REST endpoints, OpenAPI (/docs), WebSocket manager    │
├─────────────────────────────────────────────────────────────────────────────┤
│  [3] TRANSPORT        backend/mqtt_client.py (paho-mqtt)                    │
│                       Subscribes to MQTT topic, routes to verifier          │
├─────────────────────────────────────────────────────────────────────────────┤
│  [2] VERIFICATION     iotchain/verifier.py & iotchain/registry.py           │
│                       HMAC check, replay guard, timestamp skew validation   │
├─────────────────────────────────────────────────────────────────────────────┤
│  [1] CORE LIBRARY     iotchain/ (Framework-free Python package)             │
│                       Blockchain, Block, MerkleTree, Alerts, Storage        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## Project Structure

```text
iot-blockchain-project/
├── iotchain/               # Standalone, framework-free core Python package
│   ├── iotchain/
│   │   ├── alerts/         # AlertEngine, ThresholdRule, SuddenJumpRule
│   │   ├── storage/        # MemoryStorage, JsonFileStorage, SQLiteStorage
│   │   ├── client.py       # Stdlib-only Python REST client
│   │   ├── core.py         # Blockchain, Block, ValidationReport
│   │   ├── crypto.py       # HMAC-SHA256 signing & verification
│   │   ├── csv_importer.py # Smart CSV parser (comma/semicolon, decimal comma)
│   │   ├── merkle.py       # MerkleTree & audit proofs
│   │   ├── registry.py     # Device key registries (Memory / JSON)
│   │   └── verifier.py     # Replay & signature verification
│   └── pyproject.toml
├── backend/                # FastAPI server, MQTT subscriber, 3-node consensus sim
├── frontend/               # Plain HTML/CSS/JS dashboard
├── firmware-lib/           # Reusable Arduino/PlatformIO library (SecureIoT)
├── wokwi-sensors/          # Wokwi ESP32 + DHT22 simulation project
├── examples/               # Standalone core, agriculture sensor, REST & JS examples
├── tools/                  # fake_device.py CLI simulator for testing attacks
├── tests/                  # 44 pytest unit & integration tests
├── config.yaml             # Central configuration
├── devices.json            # Demo device registry (demo keys only)
├── .env.example            # Environment variable overrides template
├── start.bat / start.sh    # One-command launch scripts
├── CONTRIBUTING.md         # Contribution guidelines
└── LICENSE                 # MIT License
```

---

## Installation & Configuration

### Prerequisites
- Python **3.11+**
- Git

### 1. Clone the repository
```bash
git clone https://github.com/<your-username>/iot-blockchain-project.git
cd iot-blockchain-project
```

### 2. Create a virtual environment & install dependencies
```bash
python -m venv .venv

# Windows:
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\pip install -e iotchain/

# Linux / macOS:
.venv/bin/pip install -r requirements.txt
.venv/bin/pip install -e iotchain/
```

*(Optional)* Copy `.env.example` to `.env` if you want to customize settings via environment variables instead of editing `config.yaml`.

---

## Environment Variables

All settings in `config.yaml` can be overridden via environment variables (see `.env.example`):

| Variable | Default | Description |
|---|---|---|
| `IOTCHAIN_DIFFICULTY` | `3` | Proof-of-Work leading zeros required |
| `IOTCHAIN_STORAGE_TYPE` | `sqlite` | Storage backend (`sqlite`, `json`, or `memory`) |
| `IOTCHAIN_STORAGE_PATH` | `chain.sqlite3` | Database or JSON file path |
| `IOTCHAIN_HOST` | `0.0.0.0` | API server bind host |
| `IOTCHAIN_PORT` | `8000` | API server port |
| `MQTT_BROKER` | `broker.hivemq.com` | MQTT broker hostname (set `none` to disable) |
| `MQTT_PORT` | `1883` | MQTT broker port |
| `MQTT_TOPIC` | `iotchain-proj2026/readings` | Shared MQTT topic |
| `IOTCHAIN_DISABLE_MQTT` | `0` | Set to `1` to skip MQTT startup |
| `IOTCHAIN_DEVICES_FILE` | `devices.json` | Path to registered device keys |

---

## How to Run the Project

### Start the Backend & Dashboard
- **Windows:** `start.bat`
- **Linux/macOS:** `./start.sh`

Open **http://localhost:8000** in your browser for the dashboard, or **http://localhost:8000/docs** for the interactive Swagger/OpenAPI documentation.

### Simulate IoT Devices (No Hardware Required)
Use the built-in **"Start Virtual Sensor"** button in the dashboard, or run the CLI simulator:
```bash
# Send valid signed readings
.venv\Scripts\python.exe tools\fake_device.py --device-id TEMP-LIVINGROOM --count 5

# Test security rejections
.venv\Scripts\python.exe tools\fake_device.py --tamper-sig
.venv\Scripts\python.exe tools\fake_device.py --replay
.venv\Scripts\python.exe tools\fake_device.py --unknown-device
```

### Running Tests
```bash
.venv\Scripts\python.exe -m pytest tests/ -v
```

---

## API Documentation & Examples

Key REST endpoints under `/api/v1/`:
- `GET /api/v1/chain` — Retrieve the full blockchain and metadata.
- `GET /api/v1/validate` — Run cryptographic audit across all blocks.
- `POST /api/v1/import-csv` — Upload a CSV file or raw CSV text to mine into blocks.
- `GET /api/v1/export` — Export the full ledger as JSON.
- `GET /api/v1/export/csv` — Recover and download original sensor data as `recovered_sensor_data.csv` (blocked with HTTP 409 if the chain is invalid).
- `POST /api/v1/tamper/{index}` & `POST /api/v1/repair` — Educational attack & re-mining endpoints.
- `WS /ws` — Live WebSocket stream for new blocks, alerts, and rejected messages.

**Using `iotchain` standalone in your own Python project:**
```python
from iotchain import Blockchain, MemoryStorage

chain = Blockchain(difficulty=2, storage=MemoryStorage())
block = chain.add_record({"device_id": "SOIL-01", "moisture": 42.5}, source="sensor")
print(chain.validate().is_valid)  # True
```

See `/examples` for runnable scripts (`01_standalone_core_csv.py`, `02_soil_moisture_sensor.py`, `03_rest_client.py`, `04_client_fetch.js`).

---

## Future Improvements

- **Asymmetric Signatures (ECDSA / Ed25519):** Replace shared HMAC secret keys with public/private key pairs for stronger device identity isolation.
- **Persistent Multi-Node P2P Sync:** Upgrade the 3-node in-memory consensus simulator to real networked peer-to-peer synchronization.
- **Docker & CI/CD:** Add a `Dockerfile`, `docker-compose.yml`, and GitHub Actions workflow to run `pytest` automatically on pull requests.
- **TLS / MQTTS:** Enable encrypted MQTT transport for production deployments.

---

## Author

**[Your Name]**  
- GitHub: [@your-username](https://github.com/your-username)  
- LinkedIn: [Your LinkedIn Profile](https://linkedin.com/in/your-profile)  

*Licensed under the [MIT License](LICENSE).*
