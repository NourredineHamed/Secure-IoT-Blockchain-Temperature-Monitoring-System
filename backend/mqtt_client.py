"""
MQTT Transport subscriber for IoT telemetry messages.
Listens to public broker, parses incoming packets, triggers verification,
mines blocks into the blockchain, and dispatches events to WebSocket subscribers.
"""

from __future__ import annotations

import json
import logging
import threading
import time
from typing import Any, Callable, Dict, Optional

import paho.mqtt.client as mqtt

from iotchain import Blockchain, ReadingVerifier
from .config import MQTTConfig

logger = logging.getLogger("IoTChain.MQTT")


class MQTTSubscriber:
    """
    Subscribes to an MQTT broker and processes signed IoT telemetry streams.
    """

    def __init__(
        self,
        config: MQTTConfig,
        verifier: ReadingVerifier,
        blockchain: Blockchain,
        on_new_block: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_rejected: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_alert: Optional[Callable[[Dict[str, Any]], None]] = None,
        alert_engine: Optional[Any] = None,
        consensus_sim: Optional[Any] = None,
    ) -> None:
        self.config = config
        self.verifier = verifier
        self.blockchain = blockchain
        self.on_new_block = on_new_block
        self.on_rejected = on_rejected
        self.on_alert = on_alert
        self.alert_engine = alert_engine
        self.consensus_sim = consensus_sim

        self._client: Optional[mqtt.Client] = None
        self._running = False
        self._lock = threading.Lock()
        self.last_connected_time: Optional[float] = None
        self.is_connected = False

    def _init_client(self) -> mqtt.Client:
        # Detect paho-mqtt v2 vs v1
        try:
            from paho.mqtt.enums import CallbackAPIVersion
            client = mqtt.Client(
                callback_api_version=CallbackAPIVersion.VERSION2,
                client_id=f"{self.config.client_id}-{int(time.time())}"
            )
        except Exception:
            client = mqtt.Client(
                client_id=f"{self.config.client_id}-{int(time.time())}"
            )

        client.on_connect = self._on_connect
        client.on_disconnect = self._on_disconnect
        client.on_message = self._on_message
        return client

    def _on_connect(self, client: Any, userdata: Any, flags: Any, rc: Any, properties: Any = None) -> None:
        return_code = getattr(rc, "value", rc)
        if return_code == 0:
            self.is_connected = True
            self.last_connected_time = time.time()
            logger.info(f"Connected to MQTT broker at {self.config.broker}:{self.config.port}")
            client.subscribe(self.config.topic)
            logger.info(f"Subscribed to topic: {self.config.topic}")
        else:
            self.is_connected = False
            logger.warning(f"MQTT connection failed with code {return_code}")

    def _on_disconnect(self, client: Any, userdata: Any, flags_or_rc: Any = None, rc: Any = None, properties: Any = None) -> None:
        self.is_connected = False
        logger.info("Disconnected from MQTT broker.")

    def _on_message(self, client: Any, userdata: Any, msg: Any) -> None:
        try:
            payload_str = msg.payload.decode("utf-8")
            data = json.loads(payload_str)
        except Exception as e:
            logger.warning(f"Failed to decode incoming MQTT message: {e}")
            return

        self.process_incoming_reading(data)

    def process_incoming_reading(self, payload: Dict[str, Any]) -> None:
        """
        Verify incoming reading, add to blockchain if valid, or record rejection if invalid.
        Thread-safe execution.
        """
        with self._lock:
            # 1. Verify reading against cryptographic signature, counter, and registry
            res = self.verifier.verify(payload)

            if not res.is_valid:
                logger.warning(f"Rejected telemetry reading from '{res.device_id}': {res.reason} [{res.error_code}]")
                if self.on_rejected:
                    rejected_event = {
                        "device_id": res.device_id or "UNKNOWN",
                        "reason": res.reason or "Unknown rejection",
                        "error_code": res.error_code or "REJECTED",
                        "timestamp": time.time(),
                        "raw_payload": payload
                    }
                    self.on_rejected(rejected_event)
                return

            # 2. Add valid record to blockchain (Mines Proof of Work)
            logger.info(f"Verified telemetry from '{res.device_id}'. Mining block...")
            block = self.blockchain.add_record(data=payload, source="sensor")
            block_dict = block.to_dict()
            logger.info(f"Block #{block.index} mined successfully (hash: {block.hash[:12]}..., nonces: {block.nonce})")

            # 3. Synchronize with multi-node consensus simulator
            if self.consensus_sim:
                self.consensus_sim.sync_block(block_dict)

            # 4. Evaluate alerts
            if self.alert_engine:
                new_alerts = self.alert_engine.evaluate_block(block_dict)
                if self.on_alert:
                    for alert in new_alerts:
                        self.on_alert(alert.to_dict())

            # 5. Notify WebSocket subscribers
            if self.on_new_block:
                self.on_new_block(block_dict)

    def start(self) -> None:
        """Start the background MQTT listening loop."""
        if self._running:
            return
        if not self.config.broker or self.config.broker.lower() in ("none", "disabled", "off"):
            logger.info("MQTT disabled via configuration.")
            return
        self._running = True
        self._client = self._init_client()
        try:
            logger.info(f"Connecting to MQTT broker: {self.config.broker}:{self.config.port}...")
            self._client.connect_async(self.config.broker, self.config.port, self.config.keepalive)
            self._client.loop_start()
        except Exception as e:
            logger.error(f"Error starting MQTT client: {e}")

    def stop(self) -> None:
        """Stop MQTT client."""
        self._running = False
        if self._client:
            try:
                self._client.loop_stop()
                self._client.disconnect()
            except Exception:
                pass
            self._client = None
