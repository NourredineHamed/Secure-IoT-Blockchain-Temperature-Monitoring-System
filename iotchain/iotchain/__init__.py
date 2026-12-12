"""
iotchain - Standalone, modular, framework-free IoT blockchain core.

Public API:
    Blockchain, Block, ValidationReport
    MerkleTree, compute_merkle_root
    StorageInterface, MemoryStorage, JsonFileStorage, SQLiteStorage
    DeviceRegistryInterface, JsonDeviceRegistry, MemoryDeviceRegistry
    ReadingVerifier, VerificationResult, RejectedEvent
    AlertRuleInterface, ThresholdRule, SuddenJumpRule, AlertEngine, AlertEvent
    CSVTelemetryImporter
    IoTChainClient
"""

from .alerts import (
    AlertEngine,
    AlertEvent,
    AlertRuleInterface,
    SuddenJumpRule,
    ThresholdRule,
)
from .client import IoTChainClient
from .core import Block, Blockchain, ValidationReport
from .crypto import (
    build_canonical_payload,
    build_canonical_payload_exact,
    compute_hmac_sha256,
    verify_hmac_sha256,
)
from .csv_importer import CSVTelemetryImporter
from .merkle import MerkleTree, compute_merkle_root
from .registry import (
    DeviceRegistryInterface,
    JsonDeviceRegistry,
    MemoryDeviceRegistry,
)
from .storage import (
    JsonFileStorage,
    MemoryStorage,
    SQLiteStorage,
    StorageInterface,
)
from .verifier import ReadingVerifier, RejectedEvent, VerificationResult

__version__ = "1.0.0"

__all__ = [
    # Core
    "Blockchain",
    "Block",
    "ValidationReport",
    # Merkle
    "MerkleTree",
    "compute_merkle_root",
    # Crypto
    "compute_hmac_sha256",
    "verify_hmac_sha256",
    "build_canonical_payload",
    "build_canonical_payload_exact",
    # Storage
    "StorageInterface",
    "MemoryStorage",
    "JsonFileStorage",
    "SQLiteStorage",
    # Registry
    "DeviceRegistryInterface",
    "JsonDeviceRegistry",
    "MemoryDeviceRegistry",
    # Verification
    "ReadingVerifier",
    "VerificationResult",
    "RejectedEvent",
    # Alerts
    "AlertRuleInterface",
    "ThresholdRule",
    "SuddenJumpRule",
    "AlertEngine",
    "AlertEvent",
    # CSV
    "CSVTelemetryImporter",
    # Client
    "IoTChainClient",
]
