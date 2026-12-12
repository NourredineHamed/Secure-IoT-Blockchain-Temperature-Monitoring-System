/**
 * BasicSecurePublisher.ino
 * Example demonstrating SecureIoT library on ESP32 with DHT22 sensor.
 */

#include <Arduino.h>
#include <DHTesp.h>
#include "SecureIoT.h"

// Configuration (can also be defined via build flags)
#ifndef DEVICE_ID
#define DEVICE_ID "TEMP-LIVINGROOM"
#endif

#ifndef SECRET_KEY
#define SECRET_KEY "secret-livingroom-key-99"
#endif

#define MQTT_TOPIC "iotchain-proj2026/readings"
#define MQTT_BROKER "broker.hivemq.com"
#define DHT_PIN 15

DHTesp dht;
SecureIoT iot(DEVICE_ID, SECRET_KEY, MQTT_TOPIC, MQTT_BROKER);

unsigned long lastReadTime = 0;
const unsigned long readInterval = 5000; // 5 seconds

void setup() {
    Serial.begin(115200);
    delay(1000);
    Serial.println("\n--- ESP32 Secure IoT Telemetry Node Starting ---");

    dht.setup(DHT_PIN, DHTesp::DHT22);
    iot.begin("Wokwi-GUEST", ""); // Connects to Wokwi Wi-Fi or local AP
}

void loop() {
    iot.loop();

    unsigned long now = millis();
    if (now - lastReadTime >= readInterval) {
        lastReadTime = now;

        TempAndHumidity measurement = dht.getTempAndHumidity();

        if (dht.getStatus() != DHTesp::ERROR_NONE) {
            Serial.printf("DHT error: %s\n", dht.getStatusString());
            return;
        }

        float temp = measurement.temperature;
        float hum = measurement.humidity;

        // Publish signed telemetry payload
        iot.publish(temp, hum);
    }
}
