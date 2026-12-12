"""
Multi-Node Consensus Simulation for educational demonstration.
Simulates a distributed network of 3 validator nodes (Node 0: Alpha, Node 1: Beta, Node 2: Gamma)
and demonstrates how Byzantine fault / tampering is detected via majority vote and automatically repaired.
"""

from __future__ import annotations

import copy
from typing import Any, Dict, List, Optional
from iotchain import Blockchain, MemoryStorage


class ConsensusSimulator:
    """
    Simulates a 3-node distributed blockchain network.
    """

    def __init__(self, difficulty: int = 3, initial_chain: Optional[List[Dict[str, Any]]] = None) -> None:
        self.difficulty = difficulty
        self.nodes: Dict[str, Blockchain] = {}
        self.node_names = ["Node-0 (Alpha)", "Node-1 (Beta)", "Node-2 (Gamma)"]

        for name in self.node_names:
            storage = MemoryStorage(initial_chain)
            chain = Blockchain(difficulty=difficulty, storage=storage, auto_init_genesis=False)
            if not initial_chain:
                # Genesis will be created
                chain._create_genesis_block()
            self.nodes[name] = chain

    def sync_block(self, block_dict: Dict[str, Any]) -> None:
        """Propagate a newly mined block across all 3 nodes."""
        for name, chain in self.nodes.items():
            # Only append if not already present
            if len(chain) == 0 or chain[-1].index < block_dict["index"]:
                chain.storage.append_block(block_dict)
                chain._load_from_storage()

    def sync_from_primary(self, primary_blocks: List[Dict[str, Any]]) -> None:
        """Reset and synchronize all nodes from primary chain."""
        for name, chain in self.nodes.items():
            chain.storage.save_chain(primary_blocks)
            chain._load_from_storage()

    def tamper_node(self, node_index: int, block_index: int, fake_data: Dict[str, Any]) -> bool:
        """Tamper with a specific node's ledger."""
        if 0 <= node_index < len(self.node_names):
            name = self.node_names[node_index]
            return self.nodes[name].tamper_block(block_index, fake_data)
        return False

    def check_consensus(self) -> Dict[str, Any]:
        """
        Evaluate consensus across the 3 nodes:
        - Check validation status of each node
        - Compare tip hashes
        - Determine majority consensus vs rogue nodes
        """
        node_statuses = []
        hash_votes: Dict[str, List[str]] = {}

        for idx, name in enumerate(self.node_names):
            chain = self.nodes[name]
            val_report = chain.validate()
            latest = chain.get_latest_block()
            tip_hash = latest.hash if latest else ""

            node_statuses.append({
                "node_index": idx,
                "node_name": name,
                "block_count": len(chain),
                "tip_hash": tip_hash,
                "is_valid": val_report.is_valid,
                "error_type": val_report.error_type,
                "error_message": val_report.error_message
            })

            if tip_hash:
                hash_votes.setdefault(tip_hash, []).append(name)

        # Determine majority
        majority_hash = None
        majority_nodes: List[str] = []
        rogue_nodes: List[str] = []

        for h, voter_nodes in hash_votes.items():
            if len(voter_nodes) >= 2:
                majority_hash = h
                majority_nodes = voter_nodes
                break

        if majority_hash:
            for s in node_statuses:
                if s["node_name"] not in majority_nodes or not s["is_valid"]:
                    rogue_nodes.append(s["node_name"])
            consensus_reached = True
        else:
            consensus_reached = False

        return {
            "consensus_reached": consensus_reached,
            "majority_hash": majority_hash,
            "majority_count": len(majority_nodes),
            "majority_nodes": majority_nodes,
            "rogue_nodes": rogue_nodes,
            "nodes": node_statuses
        }

    def resolve_consensus(self) -> Dict[str, Any]:
        """
        Repair rogue nodes by overwriting them with the majority chain.
        """
        status = self.check_consensus()
        if not status["consensus_reached"] or not status["majority_nodes"]:
            return {
                "repaired": False,
                "message": "Cannot resolve: no clear majority found."
            }

        # Find healthy donor node
        donor_name = status["majority_nodes"][0]
        donor_chain_data = self.nodes[donor_name].export()

        repaired_names = []
        for rogue in status["rogue_nodes"]:
            self.nodes[rogue].storage.save_chain(donor_chain_data)
            self.nodes[rogue]._load_from_storage()
            repaired_names.append(rogue)

        return {
            "repaired": True,
            "donor_node": donor_name,
            "repaired_nodes": repaired_names,
            "message": f"Successfully restored {len(repaired_names)} node(s) to match majority consensus."
        }
