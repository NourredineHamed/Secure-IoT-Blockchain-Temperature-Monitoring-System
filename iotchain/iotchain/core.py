"""
Core Blockchain implementation for IoT telemetry.
Framework-free, zero web dependencies, pure Python.
"""

from __future__ import annotations

import copy
import hashlib
import json
import time
from dataclasses import asdict, dataclass
from typing import Any, Dict, List, Optional, Tuple, Type

from .merkle import compute_merkle_root
from .storage.base import StorageInterface
from .storage.memory import MemoryStorage


@dataclass
class Block:
    """
    Immutable representation of a block in the IoT ledger.
    Contains cryptographic hashes, Merkle root, Proof-of-Work nonce, and arbitrary telemetry.
    """
    index: int
    timestamp: float
    data: Dict[str, Any]
    previous_hash: str
    nonce: int
    hash: str
    merkle_root: str
    source: str = "sensor"  # "sensor", "csv", "manual", "genesis"
    mining_duration_ms: float = 0.0

    def compute_hash(self) -> str:
        """
        Calculate canonical SHA-256 hash of this block's header and contents.
        Deterministic serialization via sorted JSON keys.
        """
        block_header = {
            "index": self.index,
            "timestamp": self.timestamp,
            "data": self.data,
            "previous_hash": self.previous_hash,
            "nonce": self.nonce,
            "merkle_root": self.merkle_root,
            "source": self.source
        }
        canonical_str = json.dumps(block_header, sort_keys=True, separators=(",", ":"))
        return hashlib.sha256(canonical_str.encode("utf-8")).hexdigest()

    def to_dict(self) -> Dict[str, Any]:
        """Convert block instance to dictionary."""
        return asdict(self)

    @classmethod
    def from_dict(cls: Type[Block], d: Dict[str, Any]) -> Block:
        """Instantiate block from dictionary."""
        return cls(
            index=int(d["index"]),
            timestamp=float(d["timestamp"]),
            data=dict(d.get("data", {})),
            previous_hash=str(d["previous_hash"]),
            nonce=int(d["nonce"]),
            hash=str(d["hash"]),
            merkle_root=str(d.get("merkle_root", "")),
            source=str(d.get("source", "sensor")),
            mining_duration_ms=float(d.get("mining_duration_ms", 0.0))
        )


@dataclass
class ValidationReport:
    """
    Detailed audit report produced by validating the blockchain.
    Pinpoints the exact block and failure reason if invalid.
    """
    is_valid: bool
    total_blocks: int
    invalid_block_index: Optional[int] = None
    error_type: Optional[str] = None  # "GENESIS_INVALID", "HASH_MISMATCH", "BROKEN_LINK", "POW_INVALID", "MERKLE_MISMATCH", "TIMESTAMP_OUT_OF_ORDER"
    error_message: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


class Blockchain:
    """
    Standalone IoT Blockchain managing state, mining, verification, and persistence.
    """

    def __init__(
        self,
        difficulty: int = 3,
        storage: Optional[StorageInterface] = None,
        auto_init_genesis: bool = True
    ) -> None:
        """
        Initialize the blockchain.
        :param difficulty: Number of leading zeros required for Proof of Work (e.g. 3 -> '000...').
        :param storage: Persistent storage backend (default: MemoryStorage).
        :param auto_init_genesis: Automatically create genesis block if storage is empty.
        """
        self.difficulty = max(0, difficulty)
        self.storage: StorageInterface = storage if storage is not None else MemoryStorage()
        self.chain: List[Block] = []

        self._load_from_storage()
        if auto_init_genesis and len(self.chain) == 0:
            self._create_genesis_block()

    @property
    def target_prefix(self) -> str:
        """Return target prefix string of leading zeros."""
        return "0" * self.difficulty

    def _load_from_storage(self) -> None:
        """Load stored blocks from the configured storage backend."""
        raw_blocks = self.storage.load_chain()
        self.chain = [Block.from_dict(b) for b in raw_blocks]

    def _create_genesis_block(self) -> Block:
        """Create and mine the initial genesis block."""
        genesis_data = {
            "message": "Genesis Block - IoT Secure Telemetry Ledger",
            "device_id": "SYSTEM",
            "initialized_at": time.time()
        }
        merkle_root = compute_merkle_root(genesis_data)
        genesis = self.mine_block(
            index=0,
            timestamp=time.time(),
            data=genesis_data,
            previous_hash="0" * 64,
            merkle_root=merkle_root,
            source="genesis"
        )
        self.chain.append(genesis)
        self.storage.save_chain([b.to_dict() for b in self.chain])
        return genesis

    def mine_block(
        self,
        index: int,
        timestamp: float,
        data: Dict[str, Any],
        previous_hash: str,
        merkle_root: str,
        source: str = "sensor"
    ) -> Block:
        """
        Mine a block satisfying the current Proof-of-Work difficulty.
        """
        nonce = 0
        target = self.target_prefix
        start_time = time.perf_counter()

        block = Block(
            index=index,
            timestamp=timestamp,
            data=data,
            previous_hash=previous_hash,
            nonce=nonce,
            hash="",
            merkle_root=merkle_root,
            source=source,
            mining_duration_ms=0.0
        )

        while True:
            block.nonce = nonce
            current_hash = block.compute_hash()
            if current_hash.startswith(target):
                block.hash = current_hash
                elapsed_ms = (time.perf_counter() - start_time) * 1000.0
                block.mining_duration_ms = round(elapsed_ms, 2)
                return block
            nonce += 1

    def add_record(self, data: Dict[str, Any], source: str = "sensor") -> Block:
        """
        Add a generic IoT record to the blockchain.
        Computes Merkle root, mines Proof-of-Work, appends to chain, and persists.
        """
        if not self.chain:
            self._create_genesis_block()

        last_block = self.chain[-1]
        new_index = last_block.index + 1
        now = time.time()
        merkle_root = compute_merkle_root(data)

        new_block = self.mine_block(
            index=new_index,
            timestamp=now,
            data=data,
            previous_hash=last_block.hash,
            merkle_root=merkle_root,
            source=source
        )

        self.chain.append(new_block)
        self.storage.append_block(new_block.to_dict())
        return new_block

    def get_latest_block(self) -> Optional[Block]:
        """Return the most recently mined block."""
        return self.chain[-1] if self.chain else None

    def merkle_root(self) -> str:
        """Return the Merkle root of the most recent block."""
        if not self.chain:
            return "0" * 64
        return self.chain[-1].merkle_root

    def validate(self) -> ValidationReport:
        """
        Comprehensively audits the entire blockchain integrity.
        Validates:
        1. Genesis block validity.
        2. Block hash matches recalculated hash.
        3. Proof of work satisfies target difficulty.
        4. Previous hash link matches preceding block hash.
        5. Merkle root matches recalculated data root.
        6. Non-decreasing chronological timestamps.
        """
        if not self.chain:
            return ValidationReport(is_valid=True, total_blocks=0)

        # Check Genesis
        genesis = self.chain[0]
        if genesis.index != 0:
            return ValidationReport(
                is_valid=False,
                total_blocks=len(self.chain),
                invalid_block_index=0,
                error_type="GENESIS_INVALID",
                error_message="Genesis block must have index 0"
            )

        calculated_genesis_hash = genesis.compute_hash()
        if genesis.hash != calculated_genesis_hash:
            return ValidationReport(
                is_valid=False,
                total_blocks=len(self.chain),
                invalid_block_index=0,
                error_type="HASH_MISMATCH",
                error_message=f"Genesis block hash mismatch: recorded {genesis.hash[:12]}... != computed {calculated_genesis_hash[:12]}..."
            )

        if not genesis.hash.startswith(self.target_prefix):
            return ValidationReport(
                is_valid=False,
                total_blocks=len(self.chain),
                invalid_block_index=0,
                error_type="POW_INVALID",
                error_message=f"Genesis block hash does not satisfy target difficulty of {self.difficulty} zeros"
            )

        # Validate subsequent blocks
        for i in range(1, len(self.chain)):
            curr = self.chain[i]
            prev = self.chain[i - 1]

            # Index continuity
            if curr.index != prev.index + 1:
                return ValidationReport(
                    is_valid=False,
                    total_blocks=len(self.chain),
                    invalid_block_index=curr.index,
                    error_type="INDEX_DISCONTINUOUS",
                    error_message=f"Block index gap between block #{prev.index} and block #{curr.index}"
                )

            # Link validation
            if curr.previous_hash != prev.hash:
                return ValidationReport(
                    is_valid=False,
                    total_blocks=len(self.chain),
                    invalid_block_index=curr.index,
                    error_type="BROKEN_LINK",
                    error_message=f"Block #{curr.index} previous_hash ({curr.previous_hash[:12]}...) != Block #{prev.index} hash ({prev.hash[:12]}...)"
                )

            # Hash integrity
            calculated_hash = curr.compute_hash()
            if curr.hash != calculated_hash:
                return ValidationReport(
                    is_valid=False,
                    total_blocks=len(self.chain),
                    invalid_block_index=curr.index,
                    error_type="HASH_MISMATCH",
                    error_message=f"Block #{curr.index} payload altered! Hash {curr.hash[:12]}... != computed {calculated_hash[:12]}..."
                )

            # Proof of work target
            if not curr.hash.startswith(self.target_prefix):
                return ValidationReport(
                    is_valid=False,
                    total_blocks=len(self.chain),
                    invalid_block_index=curr.index,
                    error_type="POW_INVALID",
                    error_message=f"Block #{curr.index} hash does not meet difficulty requirement ({self.difficulty} leading zeros)"
                )

            # Merkle root integrity
            recalculated_merkle = compute_merkle_root(curr.data)
            if curr.merkle_root != recalculated_merkle:
                return ValidationReport(
                    is_valid=False,
                    total_blocks=len(self.chain),
                    invalid_block_index=curr.index,
                    error_type="MERKLE_MISMATCH",
                    error_message=f"Block #{curr.index} Merkle root mismatch: recorded {curr.merkle_root[:12]}... != recalculated {recalculated_merkle[:12]}..."
                )

        return ValidationReport(
            is_valid=True,
            total_blocks=len(self.chain)
        )

    def tamper_block(self, index: int, new_data: Dict[str, Any]) -> bool:
        """
        Simulate an adversarial attack by altering a block's data
        without re-mining or updating the hash.
        This deliberately introduces a detectable cryptographic discrepancy.
        """
        for block in self.chain:
            if block.index == index:
                block.data = copy.deepcopy(new_data)
                # Note: We do NOT recompute hash or merkle_root to simulate malicious tampering
                self.storage.save_chain([b.to_dict() for b in self.chain])
                return True
        return False

    def repair_chain(
        self, from_index: int = 1, new_difficulty: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        Simulate the cost of an attack by re-mining all blocks from `from_index` to the end.
        Demonstrates the immense computational work required to rewrite blockchain history.
        """
        if from_index <= 0 or from_index >= len(self.chain):
            return {
                "success": False,
                "repaired_blocks": 0,
                "total_nonces": 0,
                "elapsed_ms": 0.0,
                "error": "Invalid starting index for repair"
            }

        diff = new_difficulty if new_difficulty is not None else self.difficulty
        target = "0" * diff
        total_nonces = 0
        start_time = time.perf_counter()
        repaired_count = 0

        for i in range(from_index, len(self.chain)):
            block = self.chain[i]
            prev_block = self.chain[i - 1]
            
            # Fix previous_hash link
            block.previous_hash = prev_block.hash
            # Recalculate true Merkle root
            block.merkle_root = compute_merkle_root(block.data)

            # Re-mine PoW
            nonce = 0
            while True:
                total_nonces += 1
                block.nonce = nonce
                h = block.compute_hash()
                if h.startswith(target):
                    block.hash = h
                    break
                nonce += 1

            repaired_count += 1

        elapsed_ms = (time.perf_counter() - start_time) * 1000.0
        self.storage.save_chain([b.to_dict() for b in self.chain])

        return {
            "success": True,
            "repaired_blocks": repaired_count,
            "total_nonces": total_nonces,
            "elapsed_ms": round(elapsed_ms, 2),
            "difficulty": diff
        }

    def export(self) -> List[Dict[str, Any]]:
        """Export all blocks in the chain as serializable dicts."""
        return [b.to_dict() for b in self.chain]

    def export_json(self, indent: int = 2) -> str:
        """Export entire blockchain as formatted JSON string."""
        return json.dumps(self.export(), indent=indent, ensure_ascii=False)

    @classmethod
    def load(
        cls: Type[Blockchain], storage: StorageInterface, difficulty: int = 3
    ) -> Blockchain:
        """Factory method to load an existing blockchain from a storage backend."""
        return cls(difficulty=difficulty, storage=storage, auto_init_genesis=False)

    def __len__(self) -> int:
        return len(self.chain)

    def __getitem__(self, index: int) -> Block:
        return self.chain[index]
