/**
 * SecureIoT.cpp
 * Implementation of SecureIoT library for ESP32.
 */

#include "SecureIoT.h"

SecureIoT::SecureIoT(
    const char* deviceId,
    const char* secretKey,
    const char* mqttTopic,
    const char* mqttBroker,
    uint16_t mqttPort
) : _deviceId(deviceId),
    _secretKey(secretKey),
    _mqttTopic(mqttTopic),
    _mqttBroker(mqttBroker),
    _mqttPort(mqttPort),
    _counter(0),
    _mqttClient(_wifiClient)
{
}

bool SecureIoT::begin(
    const char* wifiSsid,
    const char* wifiPassword,
    const char* ntpServer
) {
    Serial.println("\n[SecureIoT] Initializing Secure IoT node...");
    Serial.printf("[SecureIoT] Device ID: %s\n", _deviceId);
    Serial.printf("[SecureIoT] Target Broker: %s:%d\n", _mqttBroker, _mqttPort);
    Serial.printf("[SecureIoT] Topic: %s\n", _mqttTopic);

    // 1. Connect to Wi-Fi
    Serial.printf("[SecureIoT] Connecting to Wi-Fi: %s", wifiSsid);
    WiFi.mode(WIFI_STA);
    WiFi.begin(wifiSsid, wifiPassword);

    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 40) {
        delay(500);
        Serial.print(".");
        attempts++;
    }

    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("\n[SecureIoT] ERROR: Failed to connect to Wi-Fi.");
        return false;
    }

    Serial.println("\n[SecureIoT] Wi-Fi connected successfully!");
    Serial.printf("[SecureIoT] IP Address: %s\n", WiFi.localIP().toString().c_str());

    // 2. Sync Time via NTP (GMT 0, daylight offset 0)
    Serial.printf("[SecureIoT] Synchronizing time with NTP server (%s)...\n", ntpServer);
    configTime(0, 0, ntpServer, "time.nist.gov");

    time_t now = time(nullptr);
    attempts = 0;
    while (now < 24 * 3600 && attempts < 20) {
        delay(500);
        Serial.print(".");
        now = time(nullptr);
        attempts++;
    }

    if (now < 24 * 3600) {
        Serial.println("\n[SecureIoT] WARNING: NTP sync timed out, using fallback epoch.");
    } else {
        Serial.printf("\n[SecureIoT] NTP synchronized! Current Epoch: %ld\n", (long)now);
    }

    // 3. Configure MQTT client
    _mqttClient.setServer(_mqttBroker, _mqttPort);
    _mqttClient.setBufferSize(512); // Ensure buffer fits JSON payload + signature

    reconnectMQTT();
    return true;
}

unsigned long SecureIoT::getEpochTime() {
    time_t now;
    time(&now);
    if (now < 24 * 3600) {
        // Fallback epoch if NTP lost
        return 1700000000UL + (millis() / 1000UL);
    }
    return (unsigned long)now;
}

String SecureIoT::computeHMAC(const String &message) {
    byte hmacResult[32];
    mbedtls_md_context_t ctx;
    mbedtls_md_type_t md_type = MBEDTLS_MD_SHA256;

    mbedtls_md_init(&ctx);
    mbedtls_md_setup(&ctx, mbedtls_md_info_from_type(md_type), 1);
    mbedtls_md_hmac_starts(&ctx, (const unsigned char*)_secretKey, strlen(_secretKey));
    mbedtls_md_hmac_update(&ctx, (const unsigned char*)message.c_str(), message.length());
    mbedtls_md_hmac_finish(&ctx, hmacResult);
    mbedtls_md_free(&ctx);

    char hexResult[65];
    for (int i = 0; i < 32; i++) {
        sprintf(hexResult + (i * 2), "%02x", hmacResult[i]);
    }
    hexResult[64] = '\0';
    return String(hexResult);
}

void SecureIoT::reconnectMQTT() {
    int retries = 0;
    while (!_mqttClient.connected() && retries < 3) {
        String clientId = "ESP32-" + String(_deviceId) + "-" + String(random(0xffff), HEX);
        Serial.printf("[SecureIoT] Attempting MQTT connection as '%s'...\n", clientId.c_str());

        if (_mqttClient.connect(clientId.c_str())) {
            Serial.println("[SecureIoT] MQTT Connected!");
            return;
        } else {
            Serial.printf("[SecureIoT] Failed, rc=%d. Retrying in 2 seconds...\n", _mqttClient.state());
            delay(2000);
            retries++;
        }
    }
}

bool SecureIoT::isConnected() {
    return (WiFi.status() == WL_CONNECTED && _mqttClient.connected());
}

void SecureIoT::loop() {
    if (WiFi.status() == WL_CONNECTED) {
        if (!_mqttClient.connected()) {
            reconnectMQTT();
        }
        _mqttClient.loop();
    }
}

bool SecureIoT::publish(float temperature, float humidity) {
    if (!isConnected()) {
        loop();
        if (!isConnected()) {
            Serial.println("[SecureIoT] Cannot publish: MQTT not connected");
            return false;
        }
    }

    _counter++;
    unsigned long timestamp = getEpochTime();

    // Canonical representation string: device_id|temperature|humidity|counter|timestamp
    char tempStr[16];
    char humStr[16];
    dtostrf(temperature, 1, 2, tempStr);
    dtostrf(humidity, 1, 2, humStr);

    String canonicalMsg = String(_deviceId) + "|" +
                          String(tempStr) + "|" +
                          String(humStr) + "|" +
                          String(_counter) + "|" +
                          String(timestamp);

    String signature = computeHMAC(canonicalMsg);

    // Construct JSON payload
    String jsonPayload = "{";
    jsonPayload += "\"device_id\":\"" + String(_deviceId) + "\",";
    jsonPayload += "\"temperature\":" + String(tempStr) + ",";
    jsonPayload += "\"humidity\":" + String(humStr) + ",";
    jsonPayload += "\"counter\":" + String(_counter) + ",";
    jsonPayload += "\"timestamp\":" + String(timestamp) + ",";
    jsonPayload += "\"signature\":\"" + signature + "\"";
    jsonPayload += "}";

    Serial.println("\n----------------------------------------");
    Serial.printf("[SecureIoT] Publishing reading #%u from %s\n", _counter, _deviceId);
    Serial.printf("[SecureIoT] Canonical Message: %s\n", canonicalMsg.c_str());
    Serial.printf("[SecureIoT] HMAC-SHA256:       %s\n", signature.c_str());
    Serial.printf("[SecureIoT] Payload JSON:      %s\n", jsonPayload.c_str());

    bool success = _mqttClient.publish(_mqttTopic, jsonPayload.c_str());
    if (success) {
        Serial.println("[SecureIoT] -> Published successfully to MQTT broker.");
    } else {
        Serial.println("[SecureIoT] -> ERROR: MQTT publish failed.");
    }
    Serial.println("----------------------------------------");

    return success;
}

bool SecureIoT::publishCustom(const char* customMetricsJson, const char* canonicalMetricStr) {
    if (!isConnected()) {
        loop();
        if (!isConnected()) return false;
    }

    _counter++;
    unsigned long timestamp = getEpochTime();

    String canonicalMsg = String(_deviceId) + "|" +
                          String(canonicalMetricStr) + "|" +
                          String(_counter) + "|" +
                          String(timestamp);

    String signature = computeHMAC(canonicalMsg);

    String jsonPayload = "{";
    jsonPayload += "\"device_id\":\"" + String(_deviceId) + "\",";
    jsonPayload += String(customMetricsJson) + ",";
    jsonPayload += "\"counter\":" + String(_counter) + ",";
    jsonPayload += "\"timestamp\":" + String(timestamp) + ",";
    jsonPayload += "\"signature\":\"" + signature + "\"";
    jsonPayload += "}";

    return _mqttClient.publish(_mqttTopic, jsonPayload.c_str());
}
