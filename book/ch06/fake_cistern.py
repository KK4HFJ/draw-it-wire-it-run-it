"""A pretend cistern_node.ino, for chapter 6 without hardware.

    python fake_cistern.py [broker] [port] [start level]   (default localhost 1883 48)

Same topics, same JSON, same Last Will, same interlocks. The tank drains slowly
(the house is using water) and fills about 2 % every report while the pump runs.
Reports every 2 s instead of 10 so you don't wait.
"""
import json, random, sys, time
import paho.mqtt.client as paho

HOST = sys.argv[1] if len(sys.argv) > 1 else "localhost"
PORT = int(sys.argv[2]) if len(sys.argv) > 2 else 1883
STOP_AT = 95
FULL_AT = 90          # won't start again above this
s = {"level": float(sys.argv[3]) if len(sys.argv) > 3 else 48.0, "pump": False, "started": 0.0}

c = paho.Client(paho.CallbackAPIVersion.VERSION2, client_id="fake-cistern-node")
c.will_set("home/cistern/status", "offline", retain=True)


def set_pump(on, why=None):
    s["pump"] = on
    if on:
        s["started"] = time.time()
    c.publish("home/cistern/pump/state", "ON" if on else "OFF", retain=True)
    if why:
        c.publish("home/cistern/event", why)


def on_connect(client, userdata, flags, rc, props):
    client.publish("home/cistern/status", "online", retain=True)
    client.subscribe("home/cistern/pump/cmd")
    client.publish("home/cistern/pump/state", "ON" if s["pump"] else "OFF", retain=True)


def on_message(client, userdata, msg):
    cmd = msg.payload.decode().strip().upper()
    if cmd == "ON":
        if s["level"] >= FULL_AT:
            c.publish("home/cistern/event", "Refused: tank is full")
            set_pump(False)
        else:
            set_pump(True, "Pump started")
    elif cmd == "OFF":
        set_pump(False, "Pump stopped from the panel")


c.on_connect = on_connect
c.on_message = on_message
c.connect(HOST, PORT)
c.loop_start()
print(f"fake cistern node on {HOST}:{PORT}  (Ctrl+C to stop)", flush=True)
while True:
    s["level"] += (2.0 if s["pump"] else 0) - 0.15 + random.uniform(-0.1, 0.1)
    s["level"] = max(0.0, min(100.0, s["level"]))
    if s["pump"] and s["level"] >= STOP_AT:
        set_pump(False, "Pump stopped: tank full")
    cm = round(230 - s["level"] / 100 * 190)
    c.publish("home/cistern/telemetry",
              json.dumps({"level": round(s["level"], 1), "cm": cm, "rssi": random.randint(-70, -55)},
                         separators=(",", ":")), retain=True)
    time.sleep(2)
