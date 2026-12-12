"""
FastAPI Application for Secure IoT Blockchain Monitoring.
Exposes OpenAPI documented REST endpoints (/api/v1/...) and WebSocket for real-time telemetry updates.
Serves frontend dashboard and manages background MQTT ingestion and built-in sensor simulator.
"""

from __future__ import annotations

import asyncio
import copy
import logging
import os
import random
import time
from contextlib import asynccontextmanager
from typing import Any, Dict, List, Optional

from fastapi import (
    FastAPI,
    File,
    Form,
    HTTPException,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from iotchain import (
    AlertEngine,
    Blockchain,
    CSVTelemetryImporter,
    JsonDeviceRegistry,
    JsonFileStorage,
    MemoryStorage,
    ReadingVerifier,
    SQLiteStorage,
    SuddenJumpRule,
    ThresholdRule,
    compute_hmac_sha256,
)
from .config import AppConfig, load_config
from .consensus import ConsensusSimulator
from .mqtt_client import MQTTSubscriber

# Configure logging
logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("IoTChain.API")

# Global singleton container for app state
class AppState:
    def __init__(self) -> None:
        self.config: AppConfig = load_config()
        self.registry: JsonDeviceRegistry = None  # type: ignore
        self.verifier: ReadingVerifier = None  # type: ignore
        self.blockchain: Blockchain = None  # type: ignore
        self.alert_engine: AlertEngine = None  # type: ignore
        self.consensus_sim: ConsensusSimulator = None  # type: ignore
        self.mqtt_sub: MQTTSubscriber = None  # type: ignore
        self.device_last_seen: Dict[str, float] = {}
        self.device_stats: Dict[str, Dict[str, Any]] = {}
        self.active_websockets: List[WebSocket] = []
        self.simulator_running: bool = False
        self.simulator_task: Optional[asyncio.Task] = None
        self.simulator_counter: int = 0
        self.csv_importer = CSVTelemetryImporter(default_device_id="CSV-IMPORT")

state = AppState()


# WebSocket Connection Manager
class WebSocketManager:
    @staticmethod
    async def connect(websocket: WebSocket) -> None:
        await websocket.accept()
        state.active_websockets.append(websocket)
        logger.info(f"WebSocket client connected. Total clients: {len(state.active_websockets)}")

    @staticmethod
    def disconnect(websocket: WebSocket) -> None:
        if websocket in state.active_websockets:
            state.active_websockets.remove(websocket)
            logger.info(f"WebSocket client disconnected. Remaining clients: {len(state.active_websockets)}")

    @staticmethod
    async def broadcast(event_type: str, data: Any) -> None:
        """Send a JSON event to all connected WebSocket clients. No-op if no clients connected."""
        if not state.active_websockets:
            return  # Early exit — no clients, nothing to do
        message = {"event": event_type, "timestamp": time.time(), "data": data}
        dead_sockets: List[WebSocket] = []
        for ws in list(state.active_websockets):
            try:
                await ws.send_json(message)
            except Exception:
                dead_sockets.append(ws)
        for ws in dead_sockets:
            WebSocketManager.disconnect(ws)

    @staticmethod
    def safe_broadcast(event_type: str, data: Any) -> None:
        """Fire-and-forget broadcast. Works in both running-loop and no-loop contexts.
        In a running async context, schedules the coroutine. In tests or sync contexts,
        silently skips if no event loop is running."""
        if not state.active_websockets:
            return  # No clients — skip entirely (critical for test environments)
        try:
            loop = asyncio.get_running_loop()
            loop.create_task(WebSocketManager.broadcast(event_type, data))
        except RuntimeError:
            pass  # No running event loop (e.g., test context) — skip broadcast


def init_app_state() -> None:
    """Initialize blockchain, registries, alert rules, and consensus engines."""
    state.active_websockets.clear()
    state.device_last_seen.clear()
    cfg = state.config

    # 1. Device Registry
    state.registry = JsonDeviceRegistry(cfg.devices_registry_file)

    # 2. Reading Verifier
    state.verifier = ReadingVerifier(
        registry=state.registry,
        max_future_skew_seconds=cfg.verification.max_future_skew_seconds,
        max_past_skew_seconds=cfg.verification.max_past_skew_seconds
    )

    # 3. Storage Backend
    st_type = cfg.blockchain.storage_type.lower()
    if st_type == "json":
        storage = JsonFileStorage(cfg.blockchain.storage_path)
    elif st_type == "sqlite":
        storage = SQLiteStorage(cfg.blockchain.storage_path)
    else:
        storage = MemoryStorage()

    # 4. Blockchain Core
    state.blockchain = Blockchain(difficulty=cfg.blockchain.difficulty, storage=storage)
    logger.info(f"Blockchain initialized: {len(state.blockchain)} block(s), difficulty={cfg.blockchain.difficulty}")

    # 5. Alert Engine & Rules
    state.alert_engine = AlertEngine()
    for r in cfg.alerts_raw:
        r_type = r.get("type", "threshold").lower()
        r_name = r.get("name")
        metric = r.get("metric", "temperature")
        dev_id = r.get("device_id")
        sev = r.get("severity", "warning")

        if r_type == "threshold":
            state.alert_engine.add_rule(ThresholdRule(
                metric_name=metric,
                min_value=r.get("min_value"),
                max_value=r.get("max_value"),
                device_id=dev_id,
                rule_name=r_name,
                severity=sev
            ))
        elif r_type == "sudden_jump":
            state.alert_engine.add_rule(SuddenJumpRule(
                metric_name=metric,
                max_delta=float(r.get("max_delta", 5.0)),
                device_id=dev_id,
                rule_name=r_name,
                severity=sev
            ))

    # 6. Consensus Simulator (3 nodes)
    state.consensus_sim = ConsensusSimulator(
        difficulty=cfg.blockchain.difficulty,
        initial_chain=state.blockchain.export()
    )

    # 7. Helper callbacks for MQTT events
    def sync_broadcast_block(blk_dict: Dict[str, Any]) -> None:
        dev_id = blk_dict.get("data", {}).get("device_id", "UNKNOWN")
        state.device_last_seen[dev_id] = blk_dict.get("timestamp", time.time())
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    WebSocketManager.broadcast("new_block", blk_dict), loop
                )
        except Exception:
            pass

    def sync_broadcast_rejected(rej_dict: Dict[str, Any]) -> None:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    WebSocketManager.broadcast("rejected", rej_dict), loop
                )
        except Exception:
            pass

    def sync_broadcast_alert(alert_dict: Dict[str, Any]) -> None:
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                asyncio.run_coroutine_threadsafe(
                    WebSocketManager.broadcast("alert", alert_dict), loop
                )
        except Exception:
            pass

    # 8. MQTT Transport Subscriber
    state.mqtt_sub = MQTTSubscriber(
        config=cfg.mqtt,
        verifier=state.verifier,
        blockchain=state.blockchain,
        on_new_block=sync_broadcast_block,
        on_rejected=sync_broadcast_rejected,
        on_alert=sync_broadcast_alert,
        alert_engine=state.alert_engine,
        consensus_sim=state.consensus_sim
    )


# Background simulator generator
async def simulator_worker() -> None:
    logger.info("Built-in virtual sensor simulator started.")
    sim_key = state.registry.get_secret_key("SIMULATOR-01") or "secret-sim-key-12345"
    base_temp = 22.0

    while state.simulator_running:
        try:
            await asyncio.sleep(2.0)
            if not state.simulator_running:
                break

            state.simulator_counter += 1
            # Slight random walk for realistic temperature
            temp_variation = random.uniform(-0.4, 0.4)
            base_temp = max(15.0, min(35.0, base_temp + temp_variation))
            hum = round(45.0 + random.uniform(-3.0, 3.0), 2)
            temp = round(base_temp, 2)
            now = int(time.time())

            # Generate HMAC
            canonical = f"SIMULATOR-01|{temp:.2f}|{hum:.2f}|{state.simulator_counter}|{now}"
            sig = compute_hmac_sha256(sim_key, canonical)

            payload = {
                "device_id": "SIMULATOR-01",
                "temperature": temp,
                "humidity": hum,
                "counter": state.simulator_counter,
                "timestamp": now,
                "signature": sig
            }

            # Process reading via ingestion pipeline
            state.mqtt_sub.process_incoming_reading(payload)

        except asyncio.CancelledError:
            break
        except Exception as e:
            logger.error(f"Simulator error: {e}")
            await asyncio.sleep(1.0)

    logger.info("Built-in virtual sensor simulator stopped.")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    init_app_state()
    # Start MQTT background thread if enabled
    if os.environ.get("IOTCHAIN_DISABLE_MQTT", "0") != "1":
        state.mqtt_sub.start()
    yield
    # Shutdown
    state.simulator_running = False
    if state.simulator_task:
        state.simulator_task.cancel()
    state.mqtt_sub.stop()


app = FastAPI(
    title="Secure IoT Blockchain Monitoring API",
    description="Tamper-proof, cryptographically signed IoT telemetry ledger with Proof-of-Work, Merkle tree verification, and live dashboard support.",
    version="1.0.0",
    docs_url="/docs",
    redoc_url="/redoc",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --- REST API MODELS ---

class TamperRequest(BaseModel):
    temperature: Optional[float] = None
    humidity: Optional[float] = None
    device_id: Optional[str] = None
    custom_field: Optional[Dict[str, Any]] = None


class RepairRequest(BaseModel):
    from_index: int = Field(default=1, ge=1, description="Block index from which to re-mine the chain")
    difficulty: Optional[int] = Field(default=None, ge=1, le=6, description="Optional override difficulty")


class RegisterDeviceRequest(BaseModel):
    device_id: str
    secret_key: str
    location: Optional[str] = "Virtual Sensor"
    model: Optional[str] = "ESP32+DHT22"


# --- REST API ENDPOINTS (/api/v1/...) ---

@app.get("/api/v1/chain", summary="Get Blockchain", tags=["Blockchain"])
def get_chain() -> Dict[str, Any]:
    """Retrieve full blockchain ledger, difficulty, and block count."""
    return {
        "difficulty": state.blockchain.difficulty,
        "target_prefix": state.blockchain.target_prefix,
        "total_blocks": len(state.blockchain),
        "chain": state.blockchain.export()
    }


@app.get("/api/v1/block/{index}", summary="Get Specific Block", tags=["Blockchain"])
def get_block(index: int) -> Dict[str, Any]:
    """Retrieve details for a single block by index."""
    if index < 0 or index >= len(state.blockchain):
        raise HTTPException(status_code=404, detail=f"Block #{index} not found")
    return state.blockchain[index].to_dict()


@app.get("/api/v1/validate", summary="Validate Blockchain Integrity", tags=["Audit & Security"])
def validate_chain() -> Dict[str, Any]:
    """
    Perform cryptographic audit of entire blockchain.
    Verifies hashes, Proof-of-Work, block links, and Merkle roots.
    Pinpoints invalid block number and reason if tampered.
    """
    report = state.blockchain.validate()
    return report.to_dict()


@app.post("/api/v1/import-csv", summary="Import Sensor CSV File", tags=["Data Ingestion"])
def import_csv(
    file: Optional[UploadFile] = File(None),
    device_id: Optional[str] = Form("CSV-IMPORT"),
    csv_raw_text: Optional[str] = Form(None)
) -> Dict[str, Any]:
    """
    Import sensor readings from a CSV file (or raw string) into the blockchain.
    Supports comma and semicolon separators, European decimal commas, and header auto-detection.
    Mines each row as a block tagged with source='csv'.
    Note: file upload (UploadFile) is handled via FormData in the HTTP layer;
          csv_raw_text is used for direct string input (e.g., tests, API clients).
    """
    content = ""
    if csv_raw_text:
        content = csv_raw_text
    elif file:
        # In live server context read sync-safe (file.file is a SpooledTemporaryFile)
        try:
            content = file.file.read().decode("utf-8", errors="replace")
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"Failed to read uploaded file: {exc}") from exc
    else:
        raise HTTPException(status_code=400, detail="Either 'file' or 'csv_raw_text' must be provided.")

    target_dev = device_id or "CSV-IMPORT"
    records = state.csv_importer.parse_csv(content, device_id=target_dev)

    if not records:
        raise HTTPException(status_code=400, detail="No valid sensor rows found in CSV.")

    mined_blocks = []
    for rec in records:
        # Mine block (CPU-bound, synchronous)
        block = state.blockchain.add_record(data=rec, source="csv")
        blk_dict = block.to_dict()
        mined_blocks.append(blk_dict)

        # Update last seen
        state.device_last_seen[target_dev] = rec.get("timestamp", time.time())

        # Sync consensus
        if state.consensus_sim:
            state.consensus_sim.sync_block(blk_dict)

        # Check alerts + broadcast (fire-and-forget, no-op in test contexts)
        new_alerts = state.alert_engine.evaluate_block(blk_dict)
        for a in new_alerts:
            WebSocketManager.safe_broadcast("alert", a.to_dict())

        WebSocketManager.safe_broadcast("new_block", blk_dict)

    WebSocketManager.safe_broadcast("chain_status", state.blockchain.validate().to_dict())

    return {
        "success": True,
        "imported_rows": len(records),
        "device_id": target_dev,
        "first_block_index": mined_blocks[0]["index"] if mined_blocks else None,
        "last_block_index": mined_blocks[-1]["index"] if mined_blocks else None,
    }


@app.post("/api/v1/tamper/{index}", summary="Simulate Tamper Attack", tags=["Attack & Demo"])
def tamper_block(index: int, req: Optional[TamperRequest] = None) -> Dict[str, Any]:
    """
    Tamper with a block's data without re-mining or updating the cryptographic hash.
    Used for educational demonstrations of tamper detection.
    """
    if index <= 0 or index >= len(state.blockchain):
        raise HTTPException(status_code=400, detail=f"Cannot tamper index {index}. (Genesis block or out of range)")

    target_block = state.blockchain[index]
    new_data = copy.deepcopy(target_block.data)

    if req:
        if req.temperature is not None:
            new_data["temperature"] = req.temperature
        if req.humidity is not None:
            new_data["humidity"] = req.humidity
        if req.device_id is not None:
            new_data["device_id"] = req.device_id
        if req.custom_field:
            new_data.update(req.custom_field)
    else:
        # Default tamper: artificially inflate temperature by 15°C
        curr_temp = float(new_data.get("temperature", 20.0))
        new_data["temperature"] = round(curr_temp + 15.0, 2)
        new_data["TAMPERED"] = True

    success = state.blockchain.tamper_block(index, new_data)
    if not success:
        raise HTTPException(status_code=500, detail="Failed to tamper block.")

    # Validate chain to get instant mismatch report
    report = state.blockchain.validate()
    WebSocketManager.safe_broadcast("tampered", {
        "block_index": index,
        "tampered_data": new_data,
        "validation_report": report.to_dict()
    })

    return {
        "success": True,
        "tampered_block_index": index,
        "original_hash": target_block.hash,
        "is_chain_now_valid": report.is_valid,
        "validation_report": report.to_dict()
    }


@app.post("/api/v1/repair", summary="Repair Blockchain / Re-mine Following Blocks", tags=["Attack & Demo"])
def repair_chain(req: RepairRequest) -> Dict[str, Any]:
    """
    Simulate the attack cost by re-computing hashes and re-mining all blocks from `from_index` to the tip.
    Shows the total nonces and time needed to rewrite history.
    """
    result = state.blockchain.repair_chain(from_index=req.from_index, new_difficulty=req.difficulty)
    report = state.blockchain.validate()

    # Re-sync consensus
    if state.consensus_sim:
        state.consensus_sim.sync_from_primary(state.blockchain.export())

    WebSocketManager.safe_broadcast("repaired", {
        "repair_result": result,
        "validation_report": report.to_dict()
    })

    return {
        **result,
        "validation_report": report.to_dict()
    }


@app.get("/api/v1/export", summary="Export Blockchain JSON", tags=["Blockchain"])
def export_chain() -> Dict[str, Any]:
    """Export complete ledger state as JSON."""
    return {
        "exported_at": time.time(),
        "total_blocks": len(state.blockchain),
        "difficulty": state.blockchain.difficulty,
        "blocks": state.blockchain.export()
    }


@app.get("/api/v1/export/csv", summary="Export Blockchain Sensor Data as CSV", tags=["Blockchain"])
def export_chain_csv() -> Any:
    """
    Export original sensor measurements stored inside the blockchain as a downloadable CSV file.

    - Skips the Genesis Block (index 0).
    - Validates chain integrity before exporting: returns 409 if tampered.
    - Extracts only original sensor fields (timestamp, device_id, temperature,
      humidity, counter, source). Never invents or duplicates blockchain metadata.
    - Supports both live MQTT blocks (source='sensor') and CSV-imported blocks
      (source='csv').
    - Sets Content-Disposition header so browsers download the file automatically
      as ``recovered_sensor_data.csv``.
    """
    import csv
    import io

    # 1. Validate chain integrity before allowing export
    report = state.blockchain.validate()
    if not report.is_valid:
        detail = f"Export blocked: Blockchain integrity verification failed."
        if report.invalid_block_index is not None:
            detail += (
                f" Block #{report.invalid_block_index} is invalid"
                f" ({report.error_type}: {report.error_message})."
            )
        raise HTTPException(status_code=409, detail=detail)

    # 2. Collect all data blocks (skip genesis at index 0)
    all_blocks = state.blockchain.export()
    data_blocks = [b for b in all_blocks if b.get("index", 0) > 0]

    # 3. Build CSV in memory — extract original sensor fields only
    output = io.StringIO()
    fieldnames = ["timestamp", "device_id", "temperature", "humidity", "counter", "source"]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore", lineterminator="\n")
    writer.writeheader()

    for blk in data_blocks:
        data = blk.get("data", {})
        row = {
            "timestamp":   data.get("timestamp",   blk.get("timestamp", "")),
            "device_id":   data.get("device_id",   ""),
            "temperature": data.get("temperature", ""),
            "humidity":    data.get("humidity",    ""),
            "counter":     data.get("counter",     ""),
            "source":      blk.get("source",       ""),
        }
        writer.writerow(row)

    csv_bytes = output.getvalue().encode("utf-8")

    return Response(
        content=csv_bytes,
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=\"recovered_sensor_data.csv\""},
    )


@app.get("/api/v1/alerts", summary="Get Telemetry Alerts", tags=["Alerts"])
def get_alerts() -> Dict[str, Any]:
    """Retrieve all triggered telemetry alerts."""
    return {
        "total_alerts": len(state.alert_engine.alerts_history),
        "alerts": state.alert_engine.get_all_alerts()
    }


@app.get("/api/v1/rejected", summary="Get Rejected Messages", tags=["Audit & Security"])
def get_rejected() -> Dict[str, Any]:
    """Retrieve history of rejected telemetry messages (unknown devices, bad signatures, replay attacks)."""
    rejected_list = state.verifier.get_rejected_events()
    return {
        "total_rejected": len(rejected_list),
        "rejected": rejected_list
    }


@app.get("/api/v1/devices", summary="Get Registered Devices", tags=["Devices"])
def get_devices() -> Dict[str, Any]:
    """List all registered IoT devices with last seen timestamps and status."""
    all_devs = state.registry.get_all_devices()
    now = time.time()
    devices_info = []

    for dev_id, item in all_devs.items():
        last_seen = state.device_last_seen.get(dev_id)
        is_online = False
        if last_seen and (now - last_seen) < 30.0:
            is_online = True

        devices_info.append({
            "device_id": dev_id,
            "has_secret_key": bool(item.get("secret_key")),
            "metadata": item.get("metadata", {}),
            "last_seen_timestamp": last_seen,
            "is_online": is_online
        })

    return {
        "total_devices": len(devices_info),
        "devices": devices_info
    }


@app.post("/api/v1/devices", summary="Register Device", tags=["Devices"])
def register_device(req: RegisterDeviceRequest) -> Dict[str, Any]:
    """Register a new device with its secret key."""
    state.registry.register_device(
        device_id=req.device_id,
        secret_key=req.secret_key,
        metadata={"location": req.location, "model": req.model}
    )
    return {"success": True, "device_id": req.device_id}


# --- Consensus Simulator Endpoints ---

@app.get("/api/v1/consensus", summary="Consensus Network Status", tags=["Consensus"])
def get_consensus() -> Dict[str, Any]:
    """Inspect status of the 3 simulated nodes and check Byzantine fault / majority agreement."""
    return state.consensus_sim.check_consensus()


@app.post("/api/v1/consensus/tamper-node/{node_index}", summary="Tamper Node in Consensus Network", tags=["Consensus"])
def tamper_consensus_node(node_index: int, block_index: int = 1) -> Dict[str, Any]:
    """Tamper with one specific node to test Byzantine fault detection."""
    fake_data = {"temperature": 99.9, "tampered_by": "Rogue Node Attack"}
    ok = state.consensus_sim.tamper_node(node_index, block_index, fake_data)
    status = state.consensus_sim.check_consensus()
    return {"tampered": ok, "consensus_status": status}


@app.post("/api/v1/consensus/resolve", summary="Resolve Consensus & Repair Rogue Nodes", tags=["Consensus"])
def resolve_consensus() -> Dict[str, Any]:
    """Automatically restore minority rogue nodes to match the majority consensus ledger."""
    return state.consensus_sim.resolve_consensus()


# --- Built-in Simulator Controls ---

@app.post("/api/v1/simulate/start", summary="Start Built-in Fake Sensor", tags=["Simulator"])
def start_simulator() -> Dict[str, Any]:
    """Start built-in sensor generator that produces signed readings every 2 seconds."""
    if not state.simulator_running:
        state.simulator_running = True
        state.simulator_task = asyncio.create_task(simulator_worker())
    return {"running": True, "message": "Virtual sensor simulation active."}


@app.post("/api/v1/simulate/stop", summary="Stop Built-in Fake Sensor", tags=["Simulator"])
def stop_simulator() -> Dict[str, Any]:
    """Stop built-in sensor generator."""
    state.simulator_running = False
    if state.simulator_task:
        state.simulator_task.cancel()
        state.simulator_task = None
    return {"running": False, "message": "Virtual sensor simulation stopped."}


@app.get("/api/v1/simulate/status", summary="Simulator Status", tags=["Simulator"])
def simulator_status() -> Dict[str, Any]:
    """Check if built-in virtual sensor is running."""
    return {
        "running": state.simulator_running,
        "counter": state.simulator_counter
    }


# --- WebSocket Endpoint ---

@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket) -> None:
    await WebSocketManager.connect(websocket)
    try:
        # Push initial snapshot
        report = state.blockchain.validate()
        snapshot = {
            "type": "init",
            "total_blocks": len(state.blockchain),
            "difficulty": state.blockchain.difficulty,
            "chain_valid": report.is_valid,
            "validation_report": report.to_dict(),
            "alerts_count": len(state.alert_engine.alerts_history),
            "rejected_count": len(state.verifier.rejected_history),
            "devices_count": len(state.registry.get_all_devices()),
            "simulator_running": state.simulator_running
        }
        await websocket.send_json({"event": "init_state", "data": snapshot})

        while True:
            # Handle client ping or messages
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_text("pong")
    except WebSocketDisconnect:
        WebSocketManager.disconnect(websocket)
    except Exception as e:
        logger.warning(f"WebSocket client error: {e}")
        WebSocketManager.disconnect(websocket)


# --- Serve Static Frontend Dashboard ---

FRONTEND_DIR = os.path.abspath(
    os.path.join(os.path.dirname(__file__), "..", "frontend")
)

if os.path.exists(FRONTEND_DIR):
    app.mount("/static", StaticFiles(directory=FRONTEND_DIR), name="static")

    @app.get("/", include_in_schema=False)
    async def serve_index():
        index_file = os.path.join(FRONTEND_DIR, "index.html")
        if os.path.exists(index_file):
            return FileResponse(index_file)
        return JSONResponse({"message": "Frontend index.html not found"}, status_code=404)
