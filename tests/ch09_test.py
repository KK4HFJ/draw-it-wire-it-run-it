"""Chapter 9: the pump house panel's alarms, end to end.

Real Mosquitto, the pretend node, the pretend n8n (with a header key) and the panel.
Telegram is caught just before it leaves the PC: only api.telegram.org calls are
intercepted, so the n8n webhooks go out for real. A power cut is driven through to
recovery; then the node vanishes."""
import json, os, subprocess, sys, tempfile, time, urllib.request
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch09")
PORT, N8N = 18841, 5679

conf = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
conf.write(f"listener {PORT} 127.0.0.1\nallow_anonymous true\n"); conf.close()
broker = subprocess.Popen(["mosquitto", "-c", conf.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)
node = subprocess.Popen([sys.executable, os.path.join(D, "fake_pumphouse.py"), "localhost", str(PORT)],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
n8n_log = tempfile.NamedTemporaryFile("w+", suffix=".log", delete=False)
n8n = subprocess.Popen([sys.executable, os.path.join(D, "fake_n8n.py"), str(N8N)],
                       env={**os.environ, "PANEL_KEY": "s3cret"}, stdout=n8n_log, stderr=subprocess.STDOUT)
os.environ.update(PW_MQTT_PORT=str(PORT), N8N_WEBHOOK_BASE=f"http://127.0.0.1:{N8N}/webhook/",
                  PANEL_KEY="s3cret", TELEGRAM_TOKEN="123456:TEST", TELEGRAM_CHAT="42")
time.sleep(1.0)

# Catch Telegram, pass everything else through
telegram = []
real_urlopen = urllib.request.urlopen
def urlopen(url, data=None, *a, **k):
    u = url if isinstance(url, str) else url.full_url
    if u.startswith("https://api.telegram.org/"):
        telegram.append((u, urllib.parse.parse_qs(data.decode())))
        class R:
            def read(self): return b'{"ok":true}'
        return R()
    return real_urlopen(url, data, *a, **k)
urllib.request.urlopen = urlopen

# Listen to what the panel publishes about its alarms
import paho.mqtt.client as paho
published = []
sub = paho.Client(paho.CallbackAPIVersion.VERSION2)
sub.on_message = lambda c, u, m: published.append(json.loads(m.payload))
sub.connect("localhost", PORT); sub.subscribe("home/pumphouse/alarms"); sub.loop_start()

if os.path.exists(os.path.join(D, "PumpHouse.db")):
    os.remove(os.path.join(D, "PumpHouse.db"))          # start each run with an empty log
from panelworks.runtime import load_form
f = load_form(os.path.join(D, "pumphouse.json"))
r = {}
say = lambda w: (node.stdin.write(w + "\n"), node.stdin.flush())
entries = lambda: {e["name"]: e["state"] for e in f.alm1.Entries}
steps = [
    (5000,  lambda: (r.update(a=(f.segPsi.Value, f.segRoom.Value, f.segFreezer.Value, f.lblMains.Caption,
                                 f.alm1.Active, f.lblSummary.Caption, f.shpAlarm.FillColor)), say("power"),
                     setattr(f, "Caption", "Pump house - title changed at run time"))),
    (20000, lambda: r.update(b=(entries(), f.shpAlarm.FillColor, f.lblN8n.Caption, f.datAlarms.RecordCount,
                                list(telegram), list(published), f.Caption))),
    (68000, lambda: (r.update(c=(entries(), f.shpAlarm.FillColor, f.lblN8n.Caption, list(telegram))),
                     f.alm1.Ack("Freeze"))),
    (69500, lambda: (r.update(d=(f.alm1.State("Freeze"), f.lblN8n.Caption)), say("ok"))),
    (105000, lambda: r.update(e=(entries(), f.alm1.State("PowerOut"), list(telegram)))),
    (106000, lambda: (f.cmdAckAll.Click())),
    (107000, lambda: (r.update(g=(entries(), f.alm1.History[:3], f.datAlarms.Query(
        "SELECT event, COUNT(*) AS n FROM alarms GROUP BY event"))), say("quit"))),
    (111000, lambda: r.update(h=(entries(), f.lblNode.Caption, f.shpAlarm.FillColor))),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(111500, f.root.quit)
f.root.mainloop()
csv = f.datAlarms.ExportCSV()
for p in (node, n8n, broker):
    p.kill()
ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:240])

a = r["a"]
check("readings arrive with no code; nothing alarms when all is well",
      float(a[0]) > 35 and float(a[1]) > 40 and a[3] == "On" and a[4] == [] and a[5] == "All normal" and a[6] == "lime green", a)
b_ent, b_lamp, b_n8n, b_rows, b_tg, b_pub, b_cap = r["b"]
check("power cut: PowerOut active after its delay, lamp orange", b_ent.get("PowerOut") == "Active" and b_lamp == "orange", (b_ent, b_lamp))
check("summary label; the panel's code leaves the title alone", b_cap == "Pump house - title changed at run time", b_cap)
check("Telegram: 'Alarm PowerOut' sent to chat 42", any("PowerOut" in t[1]["text"][0] and t[1]["chat_id"] == ["42"] and "Alarm" in t[1]["text"][0] for t in b_tg), [t[1]["text"] for t in b_tg])
check("n8n answered and set the panel's label", b_n8n.startswith("n8n: Alarm PowerOut logged"), b_n8n)
check("MQTT: the alarm published as JSON", any(p["name"] == "PowerOut" and p["state"] == "alarm" for p in b_pub), b_pub[:1])
check("log table has the alarm", b_rows >= 1, b_rows)
c_ent, c_lamp, c_n8n, c_tg = r["c"]
check("cold and no pump: Freeze and NoPressure critical; lamp red", c_ent.get("Freeze") == "Active" and c_ent.get("NoPressure") == "Active" and c_lamp == "red", (c_ent, c_lamp))
check("n8n 'emails' critical alarms", "emailed" in c_n8n, c_n8n)
d_state, d_n8n = r["d"]
check("Ack(\"Freeze\"): still holds, now Acked", d_state == "Acked", d_state)
e_ent, e_power, e_tg = r["e"]
check("power back: PowerOut Cleared but listed until acknowledged", e_power == "Cleared" and "PowerOut" in e_ent, (e_power, e_ent))
check("Telegram: a Clear message for PowerOut", any("Clear PowerOut" in t[1]["text"][0] for t in e_tg), [t[1]["text"][0][:40] for t in e_tg])
check("Telegram never sends Acks", not any("Ack" in t[1]["text"][0] for t in e_tg))
g_ent, g_hist, g_counts = r["g"]
check("Ack all: cleared alarms leave the list", "PowerOut" not in g_ent and "Freeze" not in g_ent, g_ent)
check("history and log record alarm, clear and ack", {x["event"] for x in g_counts} >= {"alarm", "clear", "ack"}, g_counts)
h_ent, h_node, h_lamp = r["h"]
check("node vanishes: Last Will -> NodeLost, critical", h_ent.get("NodeLost") == "Active" and h_node == "Offline" and h_lamp == "red", (h_ent, h_node))
check("ExportCSV wrote the log (with a BOM, for Excel)", os.path.exists(csv) and open(csv, encoding="utf-8-sig").readline().startswith("time,alarm,event"), csv)
n8n_log.seek(0); lines = n8n_log.read().splitlines()
check("pretend n8n saw Alarm, Clear and Ack events", any(" Alarm " in l for l in lines) and any(" Clear " in l for l in lines) and any(" Ack Freeze" in l for l in lines), lines[:4])
check("Telegram uses the designed caption, though the title was changed", all(t[1]["text"][0].split(" ", 1)[1].startswith("Pump house: ") for t in telegram), [t[1]["text"][0][:30] for t in telegram][:3])
os.remove(csv)
print("ALL PASS" if ok else "SOME FAILED")
