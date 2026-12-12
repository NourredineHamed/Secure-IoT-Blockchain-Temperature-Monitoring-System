/**
 * Wokwi ESP32 Sensor Application
 * Reads DHT22 sensor, signs reading with HMAC-SHA256, and publishes to HiveMQ broker.
 */

#include <Arduino.h>
#include <DHTesp.h>
#include "SecureIoT.h"

#ifndef DEVICE_ID
#define DEVICE_ID "TEMP-LIVINGROOM"
#endif

#ifndef SECRET_KEY
#define SECRET_KEY "secret-livingroom-key-99"
#endif

#ifndef MQTT_TOPIC
#define MQTT_TOPIC "iotchain-proj2026/readings"
#endif

#ifndef MQTT_BROKER
#define MQTT_BROKER "broker.hivemq.com"
#endif

#define DHT_PIN 15

DHTesp dht;
SecureIoT iot(DEVICE_ID, SECRET_KEY, MQTT_TOPIC, MQTT_BROKER);

unsigned long lastReadTime = 0;
const unsigned long readInterval = 5000; // Publish every 5 seconds

void setup() {
    Serial.begin(115200);
    delay(1000);

    Serial.println("\n=============================================");
    Serial.println("  ESP32 Secure IoT Telemetry - Wokwi Node    ");
    Serial.printf ("  Device ID:  %s\n", DEVICE_ID);
    Serial.printf ("  Broker:     %s:1883\n", MQTT_BROKER);
    Serial.printf ("  Topic:      %s\n", MQTT_TOPIC);
    Serial.println("=============================================");

    dht.setup(DHT_PIN, DHTesp::DHT22);

    // In Wokwi simulator, the network name is "Wokwi-GUEST" with no password.
    // When deploying to physical hardware, pass your local router credentials.
    iot.begin("Wokwi-GUEST", "");
}

void loop() {
    iot.loop();

    unsigned long now = millis();
    if (now - lastReadTime >= readInterval) {
        lastReadTime = now;

        TempAndHumidity measurement = dht.getTempAndHumidity();

        if (dht.getStatus() != DHTesp::ERROR_NONE) {
            Serial.printf("[Sensor Error] %s\n", dht.getStatusString());
            return;
        }

        float temp = measurement.temperature;
        float hum = measurement.humidity;

        Serial.printf("\n[Sensor Read] Raw Temp=%.2f C, Humidity=%.2f %%\n", temp, hum);

        // Compute cryptographic signature and publish to blockchain ingestion broker
        bool ok = iot.publish(temp, hum);
        if (ok) {
            Serial.println("[Status] Published and queued for Blockchain verification.");
        } else {
            Serial.println("[Status] Transmission failed. Retrying on next tick.");
        }
    }
}
