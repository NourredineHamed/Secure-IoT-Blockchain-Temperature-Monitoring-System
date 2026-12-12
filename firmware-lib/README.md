# SecureIoT Firmware Library

A reusable C++ / Arduino / PlatformIO library for ESP32 microcontrollers that provides:
- Hardware-accelerated HMAC-SHA256 signing via ESP32 `mbedtls`.
- Monotonic sequence counter to protect against replay attacks.
- Public/private MQTT publishing over Wi-Fi.
- NTP synchronization for UTC epoch timestamps.

## Reusing with Other Sensors

The library is completely decoupled from DHT22. You can use it with **any** analog or digital sensor:

### Example: Analog Soil Moisture Sensor
```cpp
#include "SecureIoT.h"

SecureIoT iot("SOIL-GARDEN-01", "my-garden-key-123", "iotchain-proj2026/readings");

void setup() {
    iot.begin("MyWiFiSSID", "MyWiFiPassword");
}

void loop() {
    iot.loop();
    int rawMoisture = analogRead(34);
    float moisturePercent = map(rawMoisture, 4095, 0, 0, 100);

    // Publish custom metric:
    // arg 1: JSON attributes to inject
    // arg 2: canonical string representation for HMAC
    iot.publishCustom(
        ("\"soil_moisture\":" + String(moisturePercent)).c_str(),
        String(moisturePercent, 2).c_str()
    );
    delay(10000);
}
```

### Running on Real Hardware
To deploy to a physical ESP32 board:
1. Replace `"Wokwi-GUEST"` with your real Wi-Fi SSID and password in `iot.begin("HomeWiFi", "SecretPassword")`.
2. Connect your sensor data line to GPIO 15 (or customize `DHT_PIN`).
3. Connect VCC to 3.3V and GND to GND.
4. Flash using PlatformIO or Arduino IDE!
