// secrets.example.h - copy this file to secrets.h, in this same folder, and fill it in.
// transformer_gateway.ino includes secrets.h, so your Wi-Fi password and broker login never go in
// the sketch itself, and the book's .gitignore keeps secrets.h out of git.
#pragma once

const char *WIFI_SSID = "your-network";
const char *WIFI_PASS = "your-password";
