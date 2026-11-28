"""Chapter 6: cistern panel over a real Mosquitto, against fake_cistern.py."""
import os, signal, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch06")
PORT = "18830"
broker = subprocess.Popen(["mosquitto", "-p", PORT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)
node = subprocess.Popen([sys.executable, os.path.join(D, "fake_cistern.py"), "localhost", PORT, "88"], stdout=subprocess.DEVNULL)
time.sleep(1.5)
os.environ["PW_MQTT_PORT"] = PORT                 # the form says ${PW_MQTT_PORT:-1883}
from panelworks.runtime import load_form
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")
f = load_form(os.path.join(D, "cistern_mqtt.json")); r = {}
def a():
    r["a"] = (f.lblLevel.Caption, f.pbLevel.Value, f.lblNode.Caption, f.shpNode.FillColor, f.lblPump.Caption, f.lblGal.Caption, f.lblSignal.Caption)
    f.cmdPumpOn.Click()
f.root.after(3000, a)
f.root.after(4500, lambda: r.update(b=(f.lblPump.Caption, f.shpPump.FillColor)))
f.root.after(12500, lambda: (r.update(c=(f.lblPump.Caption, f.pbLevel.Value, list(f.lstEvents.List))), f.cmdPumpOn.Click()))
f.root.after(14000, lambda: r.update(d=list(f.lstEvents.List)))
def kill():
    node.send_signal(signal.SIGKILL)
f.root.after(14100, kill)
f.root.after(16500, lambda: r.update(e=(f.lblNode.Caption, f.shpNode.FillColor)))
f.root.after(16600, f.root.quit); f.root.mainloop()
a = r["a"]
check("${PW_MQTT_PORT} reached the broker; retained level shown at once", a[0].endswith(" %") and a[0] != "-- %", a[0])
check("progress bar follows JSON field", 85 <= a[1] <= 92, a[1])
check("node lamp mapped from status", a[2] == "Node online" and a[3] == "lime green", a[2:4])
check("pump state mapped", a[4] == "Pump off", a[4])
check("code computed gallons", "of 1,500 gallons" in a[5], a[5])
check("rssi formatted", a[6].startswith("Wi-Fi -") and a[6].endswith(" dBm") and "." not in a[6], a[6])
check("Start publishes; lamp follows the node's reply", r["b"] == ("Pump running", "lime green"), r["b"])
# The node stops at 95 %; by the time the panel reads it, the house may have drawn it to 94.9.
check("node stopped itself at 95 % (interlock in the device)", r["c"][0] == "Pump off" and r["c"][1] >= 94 and any("tank full" in x for x in r["c"][2]), r["c"][:2])
check("node refuses Start when full", any("Refused: tank is full" in x for x in r["d"]), r["d"][:2])
check("Last Will: panel shows node offline", r["e"] == ("Node OFFLINE", "red"), r["e"])
broker.terminate()
print("ALL PASS" if ok else "SOME FAILED")
