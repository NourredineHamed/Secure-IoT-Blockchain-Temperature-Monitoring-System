"""
Configuration loader for the IoT Blockchain backend.
Reads config.yaml, supports environment variable overrides, and provides typed settings.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
import yaml


@dataclass
class BlockchainConfig:
    difficulty: int = 3
    storage_type: str = "sqlite"  # "sqlite", "json", "memory"
    storage_path: str = "chain.sqlite3"


@dataclass
class ServerConfig:
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: List[str] = field(default_factory=lambda: ["*"])


@dataclass
class MQTTConfig:
    broker: str = "broker.hivemq.com"
    port: int = 1883
    topic: str = "iotchain-proj2026/readings"
    client_id: str = "iotchain-backend-subscriber"
    keepalive: int = 60


@dataclass
class VerificationConfig:
    max_future_skew_seconds: float = 300.0
    max_past_skew_seconds: float = 31536000.0  # 1 year


@dataclass
class AppConfig:
    blockchain: BlockchainConfig = field(default_factory=BlockchainConfig)
    server: ServerConfig = field(default_factory=ServerConfig)
    mqtt: MQTTConfig = field(default_factory=MQTTConfig)
    verification: VerificationConfig = field(default_factory=VerificationConfig)
    alerts_raw: List[Dict[str, Any]] = field(default_factory=list)
    devices_registry_file: str = "devices.json"


def load_config(config_path: str = "config.yaml") -> AppConfig:
    """
    Load configuration from YAML file and apply environment variable overrides.
    """
    raw_cfg: Dict[str, Any] = {}
    if os.path.exists(config_path):
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                raw_cfg = yaml.safe_load(f) or {}
        except Exception as e:
            print(f"[Config] Warning: Could not read {config_path}: {e}")

    # Blockchain
    bc_dict = raw_cfg.get("blockchain", {})
    difficulty = int(os.environ.get("IOTCHAIN_DIFFICULTY", bc_dict.get("difficulty", 3)))
    storage_type = os.environ.get("IOTCHAIN_STORAGE_TYPE", bc_dict.get("storage_type", "sqlite")).lower()
    storage_path = os.environ.get("IOTCHAIN_STORAGE_PATH", bc_dict.get("storage_path", "chain.sqlite3"))
    blockchain_cfg = BlockchainConfig(difficulty=difficulty, storage_type=storage_type, storage_path=storage_path)

    # Server
    srv_dict = raw_cfg.get("server", {})
    host = os.environ.get("IOTCHAIN_HOST", srv_dict.get("host", "0.0.0.0"))
    port = int(os.environ.get("IOTCHAIN_PORT", srv_dict.get("port", 8000)))
    cors = srv_dict.get("cors_origins", ["*"])
    server_cfg = ServerConfig(host=host, port=port, cors_origins=cors)

    # MQTT
    mqtt_dict = raw_cfg.get("mqtt", {})
    broker = os.environ.get("MQTT_BROKER", mqtt_dict.get("broker", "broker.hivemq.com"))
    mqtt_port = int(os.environ.get("MQTT_PORT", mqtt_dict.get("port", 1883)))
    topic = os.environ.get("MQTT_TOPIC", mqtt_dict.get("topic", "iotchain-proj2026/readings"))
    client_id = os.environ.get("MQTT_CLIENT_ID", mqtt_dict.get("client_id", "iotchain-backend-subscriber"))
    keepalive = int(mqtt_dict.get("keepalive", 60))
    mqtt_cfg = MQTTConfig(broker=broker, port=mqtt_port, topic=topic, client_id=client_id, keepalive=keepalive)

    # Verification
    ver_dict = raw_cfg.get("verification", {})
    fut_skew = float(os.environ.get("IOTCHAIN_MAX_FUTURE_SKEW", ver_dict.get("max_future_skew_seconds", 300.0)))
    past_skew = float(os.environ.get("IOTCHAIN_MAX_PAST_SKEW", ver_dict.get("max_past_skew_seconds", 31536000.0)))
    ver_cfg = VerificationConfig(max_future_skew_seconds=fut_skew, max_past_skew_seconds=past_skew)

    # Alerts
    alerts_raw = raw_cfg.get("alerts", {}).get("rules", [])

    # Devices
    dev_file = os.environ.get("IOTCHAIN_DEVICES_FILE", raw_cfg.get("devices", {}).get("registry_file", "devices.json"))

    return AppConfig(
        blockchain=blockchain_cfg,
        server=server_cfg,
        mqtt=mqtt_cfg,
        verification=ver_cfg,
        alerts_raw=alerts_raw,
        devices_registry_file=dev_file
    )
