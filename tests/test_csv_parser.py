"""
Unit tests for CSVTelemetryImporter.
Tests semicolon (;) separators, European decimal commas, and header auto-detection.
"""

import pytest
from iotchain.csv_importer import CSVTelemetryImporter, detect_delimiter


def test_detect_delimiter():
    csv_comma = "timestamp,temperature,humidity\n1700000000,21.5,45.0"
    assert detect_delimiter(csv_comma) == ","

    csv_semi = "timestamp;temperature;humidity\n1700000000;21,5;45,0"
    assert detect_delimiter(csv_semi) == ";"


def test_parse_csv_comma_standard():
    csv_content = """time,temp,hum,device_id
1700000000,22.4,45.2,DEV-A
1700000005,23.1,44.8,DEV-A"""

    importer = CSVTelemetryImporter()
    records = importer.parse_csv(csv_content)
    assert len(records) == 2
    assert records[0]["device_id"] == "DEV-A"
    assert records[0]["temperature"] == 22.4
    assert records[0]["humidity"] == 45.2
    assert records[1]["temperature"] == 23.1


def test_parse_csv_semicolon_and_decimal_comma():
    csv_content = """timestamp;temperature;humidity;counter;sensor
1700000000;21,50;48,20;10;SENSOR-EUROPE
1700000005;-4,15;88,00;11;SENSOR-EUROPE"""

    importer = CSVTelemetryImporter()
    records = importer.parse_csv(csv_content)
    assert len(records) == 2
    assert records[0]["device_id"] == "SENSOR-EUROPE"
    assert records[0]["temperature"] == 21.5
    assert records[0]["humidity"] == 48.2
    assert records[0]["counter"] == 10
    # Negative decimal comma
    assert records[1]["temperature"] == -4.15
    assert records[1]["humidity"] == 88.0


def test_parse_csv_override_device_id():
    csv_content = """timestamp,degc,rh
1700000000,25.0,50.0"""

    importer = CSVTelemetryImporter(default_device_id="DEFAULT-DEV")
    records = importer.parse_csv(csv_content, device_id="OVERRIDE-DEV")
    assert len(records) == 1
    assert records[0]["device_id"] == "OVERRIDE-DEV"
    assert records[0]["temperature"] == 25.0
    assert records[0]["humidity"] == 50.0
