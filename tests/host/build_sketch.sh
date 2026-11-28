#!/bin/sh
# build_sketch.sh SKETCH.ino OUT [extra stub dir]: compile an ESP32 sketch for the PC
set -e
H=$(dirname "$0")
# No secrets.h beside the sketch (the usual case here)? Build with its secrets.example.h.
S=$(dirname "$(realpath "$1")")
SEC=""
if [ -n "$SKETCH_SECRETS" ]; then
  SEC="$SKETCH_SECRETS"                   # a test supplies its own secrets.h (e.g. with MQTT_TLS)
elif [ ! -f "$S/secrets.h" ] && [ -f "$S/secrets.example.h" ]; then
  SEC=$(mktemp -d); cp "$S/secrets.example.h" "$SEC/secrets.h"
fi
printf '#include "Arduino.h"\n#include "%s"\n' "$(realpath "$1")" > /tmp/sketch_main.cpp
g++ -std=gnu++17 -Wall ${SKETCH_FLAGS} -Wno-unused-variable -I"$H" ${3:+-I"$3"} ${SEC:+-I"$SEC"} -x c++ /tmp/sketch_main.cpp "$H/harness.cpp" -o "$2" ${SKETCH_LIBS}
