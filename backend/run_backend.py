"""
Launcher script for the IoT Blockchain backend server.
Runs uvicorn with settings loaded from config.yaml or environment variables.
"""

from __future__ import annotations

import os
import sys

# ── Path bootstrap ──────────────────────────────────────────────────────────
# This script is invoked as:  python backend/run_backend.py  (from project root)
# Python adds backend/ to sys.path[0] automatically, but NOT the project root
# (needed for `import backend.*`) nor iotchain/ (needed for the editable install
# finder to locate iotchain/iotchain/).  Fix both here, before any other import.
_project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_iotchain_src = os.path.join(_project_root, "iotchain")
for _p in (_project_root, _iotchain_src):
    if _p not in sys.path:
        sys.path.insert(0, _p)
# ─────────────────────────────────────────────────────────────────────────────

import uvicorn
from backend.config import load_config


def main() -> None:
    cfg = load_config()
    print("=" * 60)
    print("  Starting Secure IoT Blockchain Server")
    print(f"  Host:        http://{cfg.server.host}:{cfg.server.port}")
    print(f"  Docs:        http://localhost:{cfg.server.port}/docs")
    print(f"  Dashboard:   http://localhost:{cfg.server.port}/")
    print(f"  MQTT Broker: {cfg.mqtt.broker}:{cfg.mqtt.port}")
    print(f"  MQTT Topic:  {cfg.mqtt.topic}")
    print(f"  Difficulty:  {cfg.blockchain.difficulty} leading zeros")
    print("=" * 60)

    uvicorn.run(
        "backend.app:app",
        host=cfg.server.host,
        port=cfg.server.port,
        reload=False,
        log_level="info"
    )


if __name__ == "__main__":
    main()
