// secrets.example.h - copy this file to secrets.h, in this same folder, and fill it in.
// garden_node.ino includes secrets.h, so your Wi-Fi password and broker login never go in
// the sketch itself, and the book's .gitignore keeps secrets.h out of git.
#pragma once

const char* WIFI_SSID = "your-wifi";
const char* WIFI_PASS = "your-password";
const char* MQTT_HOST = "192.168.1.10";      // the PC or Pi running Mosquitto
const char* MQTT_USER = "device";            // the node account on the book's test server
const char* MQTT_PASS = "change-me";
const int   MQTT_PORT = 1883;              // 8883 for MQTT over TLS, below

// MQTT over TLS (port 8883): uncomment MQTT_TLS, set MQTT_PORT to 8883, and paste your
// broker's CA certificate (ca.crt: the public one, never a .key file) between the lines.
// The board then encrypts everything and refuses a broker whose certificate doesn't match.
// (The book's test server writes the CA as mqtt-ca.h: paste its lines here the same way.)
// #define MQTT_TLS
const char* MQTT_CA = R"(
-----BEGIN CERTIFICATE-----
paste the lines of ca.crt here
-----END CERTIFICATE-----
)";
