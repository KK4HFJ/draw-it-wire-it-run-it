#!/bin/sh
# Start the House panel as a kiosk on a Raspberry Pi (PanelWorks book, chapter 15).
# Called at login by ~/.config/autostart/panelworks.desktop.
#
# The settings come from panelworks.env, the file the test server's setup.sh writes
# (copy it to your home folder). It holds the broker's address and the panel's login,
# so it stays out of the panel's folder and out of git. NUT_HOST says where upsd runs.
set -a                                  # export every variable the file sets
# shellcheck source=/dev/null
. "$HOME/panelworks.env"
NUT_HOST="${NUT_HOST:-192.168.1.20}"    # the Pi with the UPS on its USB port
set +a
exec "$HOME/dev/pw/bin/python" -m panelworks "$HOME/panels/house/house.json" --kiosk --mcp none
