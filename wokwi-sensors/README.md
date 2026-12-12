# Wokwi ESP32 Sensor Simulation

This folder contains the ESP32 simulation for Wokwi.
The simulated sensors read temperature and humidity from a virtual DHT22, sign the readings with HMAC-SHA256, and publish them via Wi-Fi to a public HiveMQ MQTT broker (`broker.hivemq.com`).

---

## 3 Simulated Sensor Devices

| Environment | Device ID | Secret Key | Location |
|-------------|-----------|------------|----------|
| `livingroom` | `TEMP-LIVINGROOM` | `secret-livingroom-key-99` | Living Room |
| `kitchen` | `TEMP-KITCHEN` | `secret-kitchen-key-88` | Kitchen |
| `fridge` | `TEMP-FRIDGE` | `secret-fridge-key-77` | Refrigerator |

---

## Option A: Running in Wokwi Web Simulator (wokwi.com)

1. Open [https://wokwi.com/projects/new/esp32](https://wokwi.com/projects/new/esp32)
2. In the **diagram.json** tab, replace the contents with `diagram.json` from this folder.
3. In the code editor tab (`sketch.ino` or `main.cpp`), paste the consolidated sketch below:

```cpp
#include <WiFi.h>
#include <PubSubClient.h>
#include <DHTesp.h>
#include "time.h"
#include "mbedtls/md.h"

#define DEVICE_ID "TEMP-LIVINGROOM"
#define SECRET_KEY "secret-livingroom-key-99"
#define MQTT_BROKER "broker.hivemq.com"
#define MQTT_TOPIC "iotchain-proj2026/readings"
#define DHT_PIN 15

WiFiClient espClient;
PubSubClient client(espClient);
DHTesp dht;
uint32_t counter = 0;
unsigned long lastMsg = 0;

String computeHMAC(const String &payload, const String &key) {
    byte hmacResult[32];
    mbedtls_md_context_t ctx;
    mbedtls_md_init(&ctx);
    mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(MBEDTLS_MD_SHA256), 1);
    mbedtls_md_hmac_starts(&ctx, (const unsigned char*)key.c_str(), key.length());
    mbedtls_md_hmac_update(&ctx, (const unsigned char*)payload.c_str(), payload.length());
    mbedtls_md_hmac_finish(&ctx, hmacResult);
    mbedtls_md_free(&ctx);

    char hexResult[65];
    for (int i = 0; i < 32; i++) sprintf(hexResult + (i * 2), "%02x", hmacResult[i]);
    hexResult[64] = 0;
    return String(hexResult);
}

void setup() {
    Serial.begin(115200);
    dht.setup(DHT_PIN, DHTesp::DHT22);
    WiFi.begin("Wokwi-GUEST", "");
    while (WiFi.status() != WL_CONNECTED) { delay(250); Serial.print("."); }
    Serial.println("\nWiFi connected!");
    configTime(0, 0, "pool.ntp.org");
    client.setServer(MQTT_BROKER, 1883);
    client.setBufferSize(512);
}

void loop() {
    if (!client.connected()) {
        client.connect("ESP32-Wokwi-" DEVICE_ID);
    }
    client.loop();

    if (millis() - lastMsg > 5000) {
        lastMsg = millis();
        counter++;
        time_t now = time(nullptr);
        TempAndHumidity m = dht.getTempAndHumidity();

        char tStr[16], hStr[16];
        dtostrf(m.temperature, 1, 2, tStr);
        dtostrf(m.humidity, 1, 2, hStr);

        String canonical = String(DEVICE_ID) + "|" + tStr + "|" + hStr + "|" + String(counter) + "|" + String((long)now);
        String sig = computeHMAC(canonical, SECRET_KEY);

        String json = "{\"device_id\":\"" DEVICE_ID "\",\"temperature\":" + String(tStr) +
                      ",\"humidity\":" + String(hStr) + ",\"counter\":" + String(counter) +
                      ",\"timestamp\":" + String((long)now) + ",\"signature\":\"" + sig + "\"}";

        client.publish(MQTT_TOPIC, json.c_str());
        Serial.println("Published: " + json);
    }
}
```

4. In the `diagram.json`, add the DHT22 and link:
   - DHT22 VCC -> ESP32 3V3
   - DHT22 GND -> ESP32 GND
   - DHT22 SDA -> ESP32 GPIO 15
5. Click **Play**! The ESP32 connects to `Wokwi-GUEST`, syncs NTP, and publishes signed packets live to `broker.hivemq.com`.

---

## Option B: Running in VS Code / Antigravity with Wokwi Extension

1. Install the **Wokwi for VS Code** extension.
2. Build the project using PlatformIO:
   ```bash
   pio run -e livingroom
   ```
   (Or `-e kitchen`, `-e fridge`)
3. Press `F1` and select `Wokwi: Start Simulator`.
4. The virtual ESP32 will boot and stream signed readings.
