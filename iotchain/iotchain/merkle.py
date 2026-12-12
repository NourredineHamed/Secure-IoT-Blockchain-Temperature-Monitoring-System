"""
Merkle Tree implementation for data integrity verification within IoT blocks.
Pure Python, zero external dependencies.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any, List, Optional, Tuple


def _hash_bytes(data: bytes) -> str:
    """Return SHA-256 hex digest of the given bytes."""
    return hashlib.sha256(data).hexdigest()


def _hash_leaf(item: Any) -> str:
    """
    Produce a deterministic SHA-256 leaf hash for an arbitrary item.
    If the item is a dict, keys are sorted to guarantee canonical ordering.
    """
    if isinstance(item, (bytes, bytearray)):
        return _hash_bytes(bytes(item))
    if isinstance(item, str):
        return _hash_bytes(item.encode("utf-8"))
    # JSON-serialize with sorted keys
    canonical_json = json.dumps(item, sort_keys=True, separators=(",", ":"))
    return _hash_bytes(canonical_json.encode("utf-8"))


def _combine_hashes(left: str, right: str) -> str:
    """Combine two hex hashes and return SHA-256 hex digest of their concatenation."""
    combined = (left + right).encode("utf-8")
    return hashlib.sha256(combined).hexdigest()


class MerkleTree:
    """
    Merkle Tree structure for cryptographic verification of datasets.
    """

    def __init__(self, items: Optional[List[Any]] = None) -> None:
        """
        Initialize Merkle Tree with an optional list of items.
        If items is empty, root defaults to a deterministic 64-character zero-hash.
        """
        self.leaves: List[str] = []
        self.levels: List[List[str]] = []
        if items:
            self.build_tree(items)
        else:
            self.levels = [["0" * 64]]

    def build_tree(self, items: List[Any]) -> None:
        """Build the Merkle tree from raw items."""
        if not items:
            self.leaves = []
            self.levels = [["0" * 64]]
            return

        self.leaves = [_hash_leaf(item) for item in items]
        current_level = list(self.leaves)
        self.levels = [current_level]

        while len(current_level) > 1:
            next_level: List[str] = []
            # If odd count of leaves, duplicate last leaf (Bitcoin standard)
            if len(current_level) % 2 != 0:
                current_level.append(current_level[-1])

            for i in range(0, len(current_level), 2):
                parent_hash = _combine_hashes(current_level[i], current_level[i + 1])
                next_level.append(parent_hash)

            self.levels.append(next_level)
            current_level = next_level

    @property
    def root(self) -> str:
        """Return the hex Merkle root."""
        if not self.levels or not self.levels[-1]:
            return "0" * 64
        return self.levels[-1][0]

    def get_proof(self, index: int) -> List[Tuple[str, str]]:
        """
        Generate an audit proof for the leaf at `index`.
        Returns list of (sibling_hash, direction) where direction is 'left' or 'right'.
        """
        if index < 0 or index >= len(self.leaves):
            raise IndexError("Leaf index out of bounds")

        proof: List[Tuple[str, str]] = []
        curr_idx = index

        for level in self.levels[:-1]:
            # Adjust level for odd length if not already done
            working_level = list(level)
            if len(working_level) % 2 != 0:
                working_level.append(working_level[-1])

            is_right_child = (curr_idx % 2 == 1)
            sibling_idx = curr_idx - 1 if is_right_child else curr_idx + 1

            if sibling_idx < len(working_level):
                direction = "left" if is_right_child else "right"
                proof.append((working_level[sibling_idx], direction))

            curr_idx //= 2

        return proof

    @staticmethod
    def verify_proof(leaf_item: Any, proof: List[Tuple[str, str]], root: str) -> bool:
        """Verify an audit proof against a known Merkle root."""
        curr_hash = _hash_leaf(leaf_item)
        for sibling_hash, direction in proof:
            if direction == "left":
                curr_hash = _combine_hashes(sibling_hash, curr_hash)
            else:
                curr_hash = _combine_hashes(curr_hash, sibling_hash)
        return curr_hash == root


def compute_merkle_root(data: Any) -> str:
    """
    Utility function to compute Merkle root directly from data.
    If data is a dict, keys are converted to individual key-value leaf entries.
    If data is a list, each element is a leaf.
    """
    if isinstance(data, dict):
        # Convert dictionary to sorted (key, value) pairs as individual leaves
        leaves = [f"{k}:{v}" for k, v in sorted(data.items())]
        return MerkleTree(leaves).root
    elif isinstance(data, list):
        return MerkleTree(data).root
    else:
        return MerkleTree([data]).root
