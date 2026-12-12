"""
Lightweight REST client for communicating with the IoT Blockchain API.
Uses Python's standard library urllib (zero external dependencies).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Dict, List, Optional


class IoTChainClient:
    """
    Client for interacting with the /api/v1 REST endpoints of the IoT Blockchain service.
    """

    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        self.base_url = base_url.rstrip("/")
        self.api_prefix = f"{self.base_url}/api/v1"

    def _request(
        self, method: str, endpoint: str, data: Optional[Dict[str, Any]] = None, raw_body: Optional[bytes] = None, headers: Optional[Dict[str, str]] = None
    ) -> Any:
        url = f"{self.api_prefix}{endpoint}"
        req_headers = {"User-Agent": "IoTChainClient/1.0"}
        if headers:
            req_headers.update(headers)

        payload_bytes = None
        if data is not None:
            payload_bytes = json.dumps(data).encode("utf-8")
            req_headers["Content-Type"] = "application/json"
        elif raw_body is not None:
            payload_bytes = raw_body

        req = urllib.request.Request(url, data=payload_bytes, headers=req_headers, method=method)

        try:
            with urllib.request.urlopen(req, timeout=10.0) as resp:
                resp_data = resp.read().decode("utf-8")
                if resp_data:
                    return json.loads(resp_data)
                return {}
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8")
            try:
                err_json = json.loads(err_body)
                raise RuntimeError(f"HTTP {e.code}: {err_json.get('detail', err_body)}")
            except Exception:
                raise RuntimeError(f"HTTP {e.code}: {err_body}")

    def get_chain(self) -> List[Dict[str, Any]]:
        """Fetch all blocks from the chain."""
        res = self._request("GET", "/chain")
        return res.get("chain", [])

    def validate_chain(self) -> Dict[str, Any]:
        """Validate entire chain and get cryptographic integrity report."""
        return self._request("GET", "/validate")

    def export_chain(self) -> Dict[str, Any]:
        """Export raw chain JSON dump."""
        return self._request("GET", "/export")

    def get_devices(self) -> Dict[str, Any]:
        """Fetch all registered IoT devices."""
        return self._request("GET", "/devices")

    def get_alerts(self) -> List[Dict[str, Any]]:
        """Fetch active telemetry alerts."""
        res = self._request("GET", "/alerts")
        return res.get("alerts", [])

    def get_rejected(self) -> List[Dict[str, Any]]:
        """Fetch rejected telemetry messages."""
        res = self._request("GET", "/rejected")
        return res.get("rejected", [])

    def import_csv(self, csv_text: str, device_id: str = "CSV-IMPORT") -> Dict[str, Any]:
        """Upload raw CSV text to be parsed and blockchained."""
        boundary = "----IoTChainBoundary12345678"
        body = (
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="import.csv"\r\n'
            f"Content-Type: text/csv\r\n\r\n"
            f"{csv_text}\r\n"
            f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="device_id"\r\n\r\n'
            f"{device_id}\r\n"
            f"--{boundary}--\r\n"
        ).encode("utf-8")

        headers = {
            "Content-Type": f"multipart/form-data; boundary={boundary}"
        }
        return self._request("POST", "/import-csv", raw_body=body, headers=headers)

    def tamper_block(self, index: int, new_data: Dict[str, Any]) -> Dict[str, Any]:
        """Tamper with a block to demonstrate attack detection."""
        return self._request("POST", f"/tamper/{index}", data=new_data)

    def repair_chain(self, from_index: int = 1, difficulty: Optional[int] = None) -> Dict[str, Any]:
        """Repair chain after tampering by re-mining blocks."""
        payload: Dict[str, Any] = {"from_index": from_index}
        if difficulty is not None:
            payload["difficulty"] = difficulty
        return self._request("POST", "/repair", data=payload)
