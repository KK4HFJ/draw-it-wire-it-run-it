// secrets.example.h - copy this file to secrets.h, in this same folder, and fill it in.
// fake_esp32_ups.ino includes secrets.h, so your Wi-Fi password and broker login never go in
// the sketch itself, and the book's .gitignore keeps secrets.h out of git.
#pragma once

const char    *WIFI_SSID  = "your-network";
const char    *WIFI_PASS  = "your-password";
const char    *TRAP_HOST  = "192.168.1.10";     // the PC running the panel
