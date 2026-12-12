"""
API Integration tests for FastAPI endpoints (/api/v1/...).
100% offline, hermetic, and fast — no event loop, no network.

All tested endpoint functions are now synchronous (def, not async def),
so asyncio.run() is never needed here. Broadcast calls are no-ops in tests
because state.active_websockets is always empty (no WS clients connected).
"""

import sys
import pytest

from backend.app import (
    state,
    init_app_state,
    get_chain,
    get_block,
    validate_chain,
    import_csv,
    tamper_block,
    repair_chain,
    get_devices,
    register_device,
    get_consensus,
    tamper_consensus_node,
    resolve_consensus,
    export_chain,
    export_chain_csv,
    RepairRequest,
    RegisterDeviceRequest,
)


@pytest.fixture(autouse=True)
def setup_test_app():
    """Reset app state before each test: memory storage, difficulty=2, MQTT disabled."""
    state.config.blockchain.storage_type = "memory"
    state.config.blockchain.difficulty = 2
    state.config.mqtt.broker = "none"
    init_app_state()
    yield


# ---------------------------------------------------------------------------
# Blockchain read endpoints
# ---------------------------------------------------------------------------

def test_get_chain_endpoint():
    """GET /api/v1/chain returns the genesis block and correct metadata."""
    res = get_chain()
    assert "chain" in res
    assert res["total_blocks"] >= 1
    assert res["difficulty"] == 2
    assert res["chain"][0]["index"] == 0


def test_get_block_endpoint():
    """GET /api/v1/block/0 returns the genesis block with sentinel previous_hash."""
    block0 = get_block(0)
    assert block0["index"] == 0
    assert block0["previous_hash"] == "0" * 64


def test_validate_chain_endpoint():
    """GET /api/v1/validate reports a fresh chain as valid."""
    res = validate_chain()
    assert res["is_valid"] is True
    assert res["total_blocks"] >= 1


# ---------------------------------------------------------------------------
# CSV import endpoint
# ---------------------------------------------------------------------------

def test_import_csv_endpoint():
    """POST /api/v1/import-csv mines two CSV rows into blocks."""
    csv_text = "timestamp,temperature,humidity,counter\n1700000000,22.5,45.0,1\n1700000005,23.0,46.0,2"
    res = import_csv(csv_raw_text=csv_text, device_id="TEST-CSV-NODE")
    assert res["success"] is True
    assert res["imported_rows"] == 2
    assert res["device_id"] == "TEST-CSV-NODE"

    chain = get_chain()
    # genesis + 2 data blocks
    assert chain["total_blocks"] >= 3


def test_import_csv_semicolon_decimal_comma():
    """POST /api/v1/import-csv handles semicolon-separated CSV with decimal commas."""
    csv_text = "timestamp;temperature;humidity\n1700000000;22,5;45,0\n1700000005;23,0;46,0"
    res = import_csv(csv_raw_text=csv_text, device_id="CSV-EU-FORMAT")
    assert res["success"] is True
    assert res["imported_rows"] == 2


# ---------------------------------------------------------------------------
# Tamper + Repair flow
# ---------------------------------------------------------------------------

def test_tamper_and_repair_flow():
    """Full attack simulation: import CSV → tamper → validate (invalid) → repair → validate (valid)."""
    # 1. Add blocks via CSV
    csv_text = "time,temp,hum,counter\n1700000000,21.0,50.0,1\n1700000005,21.5,49.0,2"
    res = import_csv(csv_raw_text=csv_text, device_id="ATTACK-TARGET")
    assert res["imported_rows"] == 2

    # 2. Tamper with block #1
    tamper_res = tamper_block(1)
    assert tamper_res["success"] is True
    assert tamper_res["is_chain_now_valid"] is False

    # 3. Check validate reports invalid
    val_res = validate_chain()
    assert val_res["is_valid"] is False
    assert val_res["invalid_block_index"] == 1

    # 4. Repair chain (re-mine from block 1 onward)
    repair_req = RepairRequest(from_index=1, difficulty=2)
    repair_res = repair_chain(repair_req)
    assert repair_res["success"] is True
    assert repair_res["repaired_blocks"] >= 2
    assert repair_res["validation_report"]["is_valid"] is True

    # 5. Confirm chain is valid again
    final_val = validate_chain()
    assert final_val["is_valid"] is True


# ---------------------------------------------------------------------------
# Device registry endpoints
# ---------------------------------------------------------------------------

def test_devices_endpoints():
    """GET /api/v1/devices lists pre-registered devices; POST registers a new one."""
    # List devices (pre-populated from devices.json)
    dev_res = get_devices()
    assert dev_res["total_devices"] > 0

    # Register new device
    new_dev = RegisterDeviceRequest(
        device_id="TEST-NEW-SENSOR",
        secret_key="secret-key-123",
        location="Lab bench 4",
        model="ESP32-S3"
    )
    reg_res = register_device(new_dev)
    assert reg_res["success"] is True
    assert reg_res["device_id"] == "TEST-NEW-SENSOR"

    # Confirm it appears in device list
    dev_res2 = get_devices()
    ids = [d["device_id"] for d in dev_res2["devices"]]
    assert "TEST-NEW-SENSOR" in ids


# ---------------------------------------------------------------------------
# Consensus simulation endpoints
# ---------------------------------------------------------------------------

def test_consensus_simulation_flow():
    """Consensus: tamper a node → detect rogue → resolve → all agree."""
    # 1. Initial consensus — all 3 nodes agree
    c_status = get_consensus()
    assert c_status["consensus_reached"] is True

    # 2. Tamper node-2 (Gamma) — the consensus sim needs at least 1 data block
    # First add a data block so there's something to tamper
    csv_text = "timestamp,temperature\n1700000000,20.0"
    import_csv(csv_raw_text=csv_text, device_id="CONSENSUS-TEST")

    t_res = tamper_consensus_node(node_index=2, block_index=1)
    assert t_res["tampered"] is True

    # 3. Verify majority consensus detects rogue node
    updated_status = get_consensus()
    assert "Node-2 (Gamma)" in updated_status["rogue_nodes"]

    # 4. Resolve consensus (majority overwrites rogue node)
    r_res = resolve_consensus()
    assert r_res["repaired"] is True

    # 5. All nodes agree again
    final_status = get_consensus()
    assert len(final_status["rogue_nodes"]) == 0
    assert final_status["consensus_reached"] is True


# ---------------------------------------------------------------------------
# Export Endpoints (JSON and CSV)
# ---------------------------------------------------------------------------

def test_export_chain_json_still_works():
    """Existing JSON export must remain completely functional and unaltered."""
    csv_text = "timestamp,temperature,humidity\n1700000000,22.5,45.0"
    import_csv(csv_raw_text=csv_text, device_id="JSON-EXPORT-DEV")

    res = export_chain()
    assert "blocks" in res
    assert "difficulty" in res
    assert "total_blocks" in res
    assert res["total_blocks"] >= 2
    assert res["blocks"][0]["index"] == 0  # includes genesis


def test_export_chain_csv_empty_or_genesis_only():
    """When chain contains only the Genesis block, CSV export succeeds with header only (genesis excluded)."""
    response = export_chain_csv()
    assert response.status_code == 200
    assert response.media_type == "text/csv"
    assert "recovered_sensor_data.csv" in response.headers["Content-Disposition"]

    content = response.body.decode("utf-8").strip()
    lines = content.split("\n")
    assert len(lines) == 1  # header only
    assert "timestamp,device_id,temperature,humidity,counter,source" in lines[0]


def test_export_chain_csv_multiple_sensor_blocks():
    """CSV export extracts original sensor measurements and excludes genesis."""
    csv_text = (
        "timestamp,temperature,humidity,counter\n"
        "1700000000,21.5,50.0,1\n"
        "1700000005,22.0,51.0,2\n"
        "1700000010,22.5,52.0,3\n"
    )
    import_csv(csv_raw_text=csv_text, device_id="SENSOR-MULTIPLE")

    response = export_chain_csv()
    assert response.status_code == 200
    content = response.body.decode("utf-8").strip()
    lines = content.split("\n")

    # Header + 3 data rows (genesis excluded)
    assert len(lines) == 4
    header = lines[0].split(",")
    assert header == ["timestamp", "device_id", "temperature", "humidity", "counter", "source"]

    # Verify values preserved
    assert "1700000000" in lines[1]
    assert "21.5" in lines[1]
    assert "50.0" in lines[1]
    assert "SENSOR-MULTIPLE" in lines[1]

    assert "22.5" in lines[3]
    assert "52.0" in lines[3]


def test_export_chain_csv_supports_both_csv_and_mqtt_blocks():
    """CSV export accurately outputs both CSV-imported and simulated live MQTT sensor blocks."""
    # 1. Add CSV-imported block
    csv_text = "timestamp,temperature,humidity\n1700000000,23.5,45.0"
    import_csv(csv_raw_text=csv_text, device_id="CSV-SRC-DEV")

    # 2. Add MQTT/sensor block via blockchain.add_record
    mqtt_payload = {
        "device_id": "MQTT-ESP32-LIVINGROOM",
        "temperature": 19.85,
        "humidity": 62.4,
        "counter": 42,
        "timestamp": 1700000020
    }
    state.blockchain.add_record(data=mqtt_payload, source="sensor")

    response = export_chain_csv()
    assert response.status_code == 200
    content = response.body.decode("utf-8").strip()
    lines = content.split("\n")
    assert len(lines) == 3  # Header + 1 CSV block + 1 MQTT block

    # Verify row 1 (csv)
    assert "CSV-SRC-DEV" in lines[1]
    assert "23.5" in lines[1]
    assert "csv" in lines[1]

    # Verify row 2 (sensor)
    assert "MQTT-ESP32-LIVINGROOM" in lines[2]
    assert "19.85" in lines[2]
    assert "62.4" in lines[2]
    assert "sensor" in lines[2]


def test_export_chain_csv_blocked_when_chain_tampered():
    """CSV export must be blocked with HTTP 409 and descriptive message if chain is tampered."""
    from fastapi import HTTPException

    csv_text = "timestamp,temperature,humidity\n1700000000,21.0,40.0"
    import_csv(csv_raw_text=csv_text, device_id="TAMPER-TEST")

    # Tamper with block #1
    tamper_block(1)

    with pytest.raises(HTTPException) as exc_info:
        export_chain_csv()

    assert exc_info.value.status_code == 409
    assert "Export blocked: Blockchain integrity verification failed" in exc_info.value.detail
    assert "Block #1 is invalid" in exc_info.value.detail
