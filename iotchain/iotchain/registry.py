"""
Device Registry interfaces and implementations for storing authorized IoT devices and keys.
"""

from __future__ import annotations

import json
import os
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional


class DeviceRegistryInterface(ABC):
    """
    Abstract interface for managing registered IoT devices and their pre-shared cryptographic keys.
    """

    @abstractmethod
    def get_device(self, device_id: str) -> Optional[Dict[str, Any]]:
        """Retrieve device record by device_id."""
        pass

    @abstractmethod
    def get_secret_key(self, device_id: str) -> Optional[str]:
        """Retrieve secret key for HMAC signature verification."""
        pass

    @abstractmethod
    def register_device(
        self, device_id: str, secret_key: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Register or update a device with its secret key and optional metadata."""
        pass

    @abstractmethod
    def get_all_devices(self) -> Dict[str, Dict[str, Any]]:
        """Return all registered devices."""
        pass

    def device_exists(self, device_id: str) -> bool:
        """Check if device is registered."""
        return self.get_device(device_id) is not None


class MemoryDeviceRegistry(DeviceRegistryInterface):
    """
    In-memory device registry implementation.
    """

    def __init__(self, initial_devices: Optional[Dict[str, Dict[str, Any]]] = None) -> None:
        self._devices: Dict[str, Dict[str, Any]] = {}
        if initial_devices:
            for dev_id, info in initial_devices.items():
                self._devices[dev_id] = dict(info)

    def get_device(self, device_id: str) -> Optional[Dict[str, Any]]:
        dev = self._devices.get(device_id)
        return dict(dev) if dev else None

    def get_secret_key(self, device_id: str) -> Optional[str]:
        dev = self._devices.get(device_id)
        return dev.get("secret_key") if dev else None

    def register_device(
        self, device_id: str, secret_key: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        entry = {
            "device_id": device_id,
            "secret_key": secret_key,
            "metadata": metadata or {}
        }
        self._devices[device_id] = entry

    def get_all_devices(self) -> Dict[str, Dict[str, Any]]:
        return {k: dict(v) for k, v in self._devices.items()}


class JsonDeviceRegistry(DeviceRegistryInterface):
    """
    JSON file backed device registry. Automatically persists registrations to disk.
    """

    def __init__(self, file_path: str = "devices.json") -> None:
        self.file_path = os.path.abspath(file_path)
        os.makedirs(os.path.dirname(self.file_path), exist_ok=True)
        self._devices: Dict[str, Dict[str, Any]] = {}
        self.reload()

    def reload(self) -> None:
        """Reload registry from disk."""
        if not os.path.exists(self.file_path):
            self._devices = {}
            return
        try:
            with open(self.file_path, "r", encoding="utf-8") as f:
                content = f.read().strip()
                if not content:
                    self._devices = {}
                    return
                data = json.loads(content)
                if isinstance(data, dict):
                    self._devices = data
                elif isinstance(data, list):
                    self._devices = {item["device_id"]: item for item in data if "device_id" in item}
        except Exception:
            self._devices = {}

    def _save(self) -> None:
        with open(self.file_path, "w", encoding="utf-8") as f:
            json.dump(self._devices, f, indent=2)

    def get_device(self, device_id: str) -> Optional[Dict[str, Any]]:
        self.reload()
        dev = self._devices.get(device_id)
        return dict(dev) if dev else None

    def get_secret_key(self, device_id: str) -> Optional[str]:
        self.reload()
        dev = self._devices.get(device_id)
        return dev.get("secret_key") if dev else None

    def register_device(
        self, device_id: str, secret_key: str, metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        self.reload()
        self._devices[device_id] = {
            "device_id": device_id,
            "secret_key": secret_key,
            "metadata": metadata or {}
        }
        self._save()

    def get_all_devices(self) -> Dict[str, Dict[str, Any]]:
        self.reload()
        return {k: dict(v) for k, v in self._devices.items()}
