"""
fake_pumphouse.py - a pretend pump house node for chapter 9, over MQTT.

    python fake_pumphouse.py [broker] [port]          (default localhost 1883)

If your broker wants a login (the book's Pi server does), set PW_MQTT_USER and
PW_MQTT_PASS first, as for the panel. A real node would log in as `device`.

Every 2 seconds it publishes, retained, to home/pumphouse/telemetry:

    {"psi": 52.1, "roomF": 47.8, "freezerF": 0.6, "mains": "on", "pump": "OFF"}

and keeps home/pumphouse/status "online", with a Last Will of "offline".

Type a word and Enter to make something go wrong:

    leak     a pipe bursts: the pump runs flat out and the pressure still falls
    freeze   the pump house heater fails: the room cools toward freezing
    door     the chest freezer's lid is left open: it warms up
    power    mains power fails: no pump, no heater (the node runs on its battery)
    ok       everything put right (temperatures recover gradually)
    quit     the node drops off the network without saying goodbye (Last Will)

Things change far faster than they would in a real pump house, so you needn't wait.
"""
import json
import os
import random
import sys
import threading
import time

import paho.mqtt.client as paho

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1883
EVERY = 2.0                                    # seconds between reports
TOPIC = "home/pumphouse"

s = {"psi": 52.0, "roomF": 48.0, "freezerF": 0.0, "pump": False,
     "leak": False, "heater_failed": False, "lid_open": False, "mains": True}
lock = threading.Lock()

c = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="fake-pumphouse-node")
if os.environ.get("PW_MQTT_USER"):
    c.username_pw_set(os.environ["PW_MQTT_USER"], os.environ.get("PW_MQTT_PASS", ""))
c.will_set(f"{TOPIC}/status", "offline", retain=True)
c.on_connect = lambda client, *a: client.publish(f"{TOPIC}/status", "online", retain=True)


def step():
    with lock:
        # The pressure tank: the house draws water; the pump cuts in at 40, out at 60
        use = 1.5 + (4.0 if s["leak"] else 0) + random.uniform(-0.3, 0.3)
        if not s["mains"]:
            s["pump"] = False
        elif s["psi"] <= 40:
            s["pump"] = True
        elif s["psi"] >= 60:
            s["pump"] = False
        s["psi"] += (4.0 if s["pump"] else 0) - use
        s["psi"] = max(0.0, min(65.0, s["psi"]))

        # The room: the heater holds it near 48 F; without it, the room cools
        heating = s["mains"] and not s["heater_failed"]
        s["roomF"] += (0.8 if s["roomF"] < 48 else -0.2) if heating else -1.0
        s["roomF"] = max(26.0, s["roomF"]) + random.uniform(-0.1, 0.1)

        # The freezer: holds 0 F; lid open or no power and it warms, slowly enough
        # that FreezerWarm (10 F, 60 s) comes well before FreezerThaw (25 F, 30 s)
        warming = s["lid_open"] or not s["mains"]
        s["freezerF"] += 0.4 if warming else (-1.0 if s["freezerF"] > 0.5 else 0)
        s["freezerF"] = min(40.0, s["freezerF"]) + random.uniform(-0.1, 0.1)

        return {"psi": round(s["psi"], 1), "roomF": round(s["roomF"], 1),
                "freezerF": round(s["freezerF"], 1), "mains": "on" if s["mains"] else "off",
                "pump": "ON" if s["pump"] else "OFF"}


def keyboard():
    for line in sys.stdin:
        w = line.strip().lower()
        with lock:
            if w == "leak":
                s["leak"] = True
            elif w == "freeze":
                s["heater_failed"] = True
            elif w == "door":
                s["lid_open"] = True
            elif w == "power":
                s["mains"] = False
            elif w == "ok":
                s.update(leak=False, heater_failed=False, lid_open=False, mains=True)
            elif w == "quit":
                # Vanish without an MQTT goodbye: the broker sends the Last Will
                print("Gone without a goodbye.", flush=True)
                os._exit(0)
            else:
                print("leak, freeze, door, power, ok or quit", flush=True)
                continue
        print(f"OK: {w}", flush=True)


c.connect(HOST, PORT, keepalive=5)
c.loop_start()
threading.Thread(target=keyboard, daemon=True).start()
print(f"Pretend pump house on {HOST}:{PORT}. Type leak, freeze, door, power, ok or quit.", flush=True)
while True:
    c.publish(f"{TOPIC}/telemetry", json.dumps(step()), retain=True)
    time.sleep(EVERY)
