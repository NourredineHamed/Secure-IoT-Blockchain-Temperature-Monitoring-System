/**
 * SecureIoT.h
 * Reusable Arduino / PlatformIO Library for signed IoT telemetry.
 * Computes HMAC-SHA256 signatures using hardware-accelerated mbedtls on ESP32,
 * maintains an incrementing monotonic counter for replay protection, and publishes over MQTT.
 */

#ifndef SECURE_IOT_H
#define SECURE_IOT_H

#include <Arduino.h>
#include <WiFi.h>
#include <WiFiClient.h>
#include <PubSubClient.h>
#include "time.h"
#include "mbedtls/md.h"

class SecureIoT {
public:
    /**
     * Constructor
     * @param deviceId Unique identifier registered in the backend
     * @param secretKey Cryptographic pre-shared secret key for HMAC
     * @param mqttTopic MQTT topic to publish telemetry to
     * @param mqttBroker Public or private MQTT broker host
     * @param mqttPort MQTT broker port (default 1883)
     */
    SecureIoT(
        const char* deviceId,
        const char* secretKey,
        const char* mqttTopic,
        const char* mqttBroker = "broker.hivemq.com",
        uint16_t mqttPort = 1883
    );

    /**
     * Initialize Wi-Fi connection, NTP time synchronization, and MQTT connection.
     * @param wifiSsid Wi-Fi network SSID (e.g. "Wokwi-GUEST" or home Wi-Fi)
     * @param wifiPassword Wi-Fi password (leave empty "" for Wokwi-GUEST)
     * @param ntpServer NTP time server (default "pool.ntp.org")
     */
    bool begin(
        const char* wifiSsid = "Wokwi-GUEST",
        const char* wifiPassword = "",
        const char* ntpServer = "pool.ntp.org"
    );

    /**
     * Publishes a signed temperature and humidity reading.
     * Automatically increments counter, fetches epoch timestamp, and signs payload.
     * @param temperature Celsius temperature reading
     * @param humidity Relative humidity percentage
     * @return true if publish succeeded, false otherwise
     */
    bool publish(float temperature, float humidity);

    /**
     * Generic signed publisher for ANY IoT telemetry sensor (soil, voltage, motion, etc.).
     * @param customMetricsJson Partial JSON string with key-values, e.g. "{\"moisture\": 42.1}"
     * @param canonicalMetricStr Canonical string segment for HMAC, e.g. "42.1"
     */
    bool publishCustom(const char* customMetricsJson, const char* canonicalMetricStr);

    /**
     * Keep MQTT connection alive and process incoming packets.
     * Call inside Arduino loop().
     */
    void loop();

    /**
     * Returns true if both Wi-Fi and MQTT are connected.
     */
    bool isConnected();

    /**
     * Get current monotonic transmission counter.
     */
    uint32_t getCounter() const { return _counter; }

    /**
     * Get device ID.
     */
    const char* getDeviceId() const { return _deviceId; }

    /**
     * Compute HMAC-SHA256 signature for an arbitrary message string.
     */
    String computeHMAC(const String &message);

private:
    const char* _deviceId;
    const char* _secretKey;
    const char* _mqttTopic;
    const char* _mqttBroker;
    uint16_t _mqttPort;

    uint32_t _counter;
    WiFiClient _wifiClient;
    PubSubClient _mqttClient;

    void reconnectMQTT();
    unsigned long getEpochTime();
};

#endif // SECURE_IOT_H
