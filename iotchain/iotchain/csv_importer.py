"""
Robust CSV parser for importing IoT telemetry datasets into the blockchain.
Supports semicolon (;) and comma (,) separators, European decimal commas,
and intelligent column header auto-detection.
"""

from __future__ import annotations

import csv
import io
import re
import time
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple


def _parse_float(val: Any) -> Optional[float]:
    """Parse string with potential decimal comma or period into float."""
    if val is None:
        return None
    s = str(val).strip()
    if not s:
        return None
    # Replace comma with period if it looks like decimal comma (e.g. 23,5 or -4,12)
    s = re.sub(r"^([+-]?\d+),(\d+)$", r"\1.\2", s)
    try:
        return float(s)
    except ValueError:
        return None


def _parse_timestamp(val: Any) -> float:
    """Parse diverse timestamp formats into epoch seconds."""
    if val is None or not str(val).strip():
        return time.time()
    s = str(val).strip()
    
    # Try numeric epoch
    try:
        f = float(s)
        # If milliseconds (e.g. 1700000000000), convert to seconds
        if f > 1e11:
            return f / 1000.0
        return f
    except ValueError:
        pass

    # Try common ISO/date string formats
    formats = [
        "%Y-%m-%dT%H:%M:%S.%fZ",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%d %H:%M:%S",
        "%d/%m/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
        "%Y-%m-%d",
    ]
    for fmt in formats:
        try:
            dt = datetime.strptime(s, fmt)
            return dt.timestamp()
        except ValueError:
            continue

    return time.time()


def detect_delimiter(sample_text: str) -> str:
    """Detect whether file uses ';' or ',' or '\t'."""
    first_lines = sample_text.splitlines()[:5]
    header = "\n".join(first_lines)
    semicolons = header.count(";")
    commas = header.count(",")
    tabs = header.count("\t")

    if semicolons > commas and semicolons > tabs:
        return ";"
    if tabs > commas:
        return "\t"
    return ","


class CSVTelemetryImporter:
    """
    Parses CSV content into standardized IoT telemetry dictionaries.
    """

    def __init__(self, default_device_id: str = "CSV-IMPORT") -> None:
        self.default_device_id = default_device_id

    def parse_csv(
        self, csv_content: str, device_id: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Parse CSV string into a list of telemetry records.
        """
        if not csv_content or not csv_content.strip():
            return []

        delimiter = detect_delimiter(csv_content)
        reader = csv.reader(io.StringIO(csv_content.strip()), delimiter=delimiter)
        
        try:
            header_row = next(reader)
        except StopIteration:
            return []

        # Normalize header keys
        headers = [h.strip().lower() for h in header_row]
        
        # Identify columns
        temp_col = self._find_column(headers, ["temperature", "temp", "degc", "celsius", "t"])
        hum_col = self._find_column(headers, ["humidity", "hum", "rh", "h", "moisture"])
        time_col = self._find_column(headers, ["timestamp", "time", "datetime", "date", "ts"])
        device_col = self._find_column(headers, ["device_id", "device", "dev_id", "sensor", "id"])
        counter_col = self._find_column(headers, ["counter", "seq", "sequence", "count", "idx"])

        records: List[Dict[str, Any]] = []
        base_time = time.time()
        row_idx = 0

        for row in reader:
            if not row or not any(field.strip() for field in row):
                continue

            row_idx += 1
            # Extract device ID
            dev = (
                device_id
                or (row[device_col].strip() if device_col is not None and device_col < len(row) and row[device_col].strip() else None)
                or self.default_device_id
            )

            # Extract temperature
            temp_val = 0.0
            if temp_col is not None and temp_col < len(row):
                parsed = _parse_float(row[temp_col])
                if parsed is not None:
                    temp_val = parsed

            # Extract humidity
            hum_val = 0.0
            if hum_col is not None and hum_col < len(row):
                parsed = _parse_float(row[hum_col])
                if parsed is not None:
                    hum_val = parsed

            # Extract timestamp
            if time_col is not None and time_col < len(row) and row[time_col].strip():
                ts = _parse_timestamp(row[time_col])
            else:
                ts = base_time + (row_idx * 5.0)

            # Extract counter
            if counter_col is not None and counter_col < len(row) and row[counter_col].strip():
                try:
                    counter = int(row[counter_col].strip())
                except ValueError:
                    counter = row_idx
            else:
                counter = row_idx

            record: Dict[str, Any] = {
                "device_id": dev,
                "temperature": round(temp_val, 2),
                "humidity": round(hum_val, 2),
                "counter": counter,
                "timestamp": round(ts, 2),
                "source": "csv"
            }

            # Preserve any extra columns in data
            for i, h in enumerate(headers):
                if i not in (temp_col, hum_col, time_col, device_col, counter_col) and i < len(row):
                    extra_val = row[i].strip()
                    parsed_num = _parse_float(extra_val)
                    record[h] = parsed_num if parsed_num is not None else extra_val

            records.append(record)

        return records

    def _find_column(self, headers: List[str], candidates: List[str]) -> Optional[int]:
        """Find index of the first matching column name."""
        for candidate in candidates:
            for idx, h in enumerate(headers):
                if h == candidate or candidate in h:
                    return idx
        return None
