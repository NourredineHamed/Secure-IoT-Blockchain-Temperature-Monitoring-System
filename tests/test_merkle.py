"""
Unit tests for Merkle tree computation and audit proofs.
"""

import pytest
from iotchain.merkle import MerkleTree, compute_merkle_root


def test_empty_merkle_tree():
    tree = MerkleTree([])
    assert tree.root == "0" * 64


def test_single_item_merkle_tree():
    tree = MerkleTree(["single-leaf"])
    assert len(tree.root) == 64
    assert tree.root != "0" * 64


def test_odd_leaves_merkle_tree():
    # Odd count: Bitcoin standard duplicates the last leaf
    leaves = ["leaf1", "leaf2", "leaf3"]
    tree = MerkleTree(leaves)
    assert len(tree.root) == 64


def test_compute_merkle_root_dict():
    data1 = {"temp": 22.5, "hum": 45.0}
    # Deterministic even if keys inserted in different order
    data2 = {"hum": 45.0, "temp": 22.5}
    root1 = compute_merkle_root(data1)
    root2 = compute_merkle_root(data2)
    assert root1 == root2
    assert len(root1) == 64


def test_merkle_audit_proof():
    items = ["record_A", "record_B", "record_C", "record_D"]
    tree = MerkleTree(items)
    root = tree.root

    # Verify proof for each leaf
    for i, item in enumerate(items):
        proof = tree.get_proof(i)
        is_valid = MerkleTree.verify_proof(item, proof, root)
        assert is_valid is True

    # Tampered leaf item fails proof
    fake_proof = tree.get_proof(0)
    assert MerkleTree.verify_proof("tampered_record", fake_proof, root) is False
