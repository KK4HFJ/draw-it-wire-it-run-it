"""Chapter 13: the ham shack panel against the pretend FT-991A (CAT over TCP), the pretend
GPS (NMEA) and the pretend KISS TNC."""
import os, subprocess, sys, time, threading
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch13")
RIG, GPS, TNC = 17013, 17014, 17015


def start(name, port):
    p = subprocess.Popen([sys.executable, "-u", os.path.join(D, name), str(port)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    out = []
    threading.Thread(target=lambda: [out.append(l.strip()) for l in p.stdout], daemon=True).start()
    return p, out


rig, rig_out = start("fake_rig.py", RIG)
gps, gps_out = start("fake_gps.py", GPS)
tnc, tnc_out = start("fake_tnc.py", TNC)
time.sleep(1.0)
os.environ.update(RIG_PORT=f"socket://127.0.0.1:{RIG}", GPS_PORT=f"socket://127.0.0.1:{GPS}",
                  TNC_PORT=f"socket://127.0.0.1:{TNC}")
os.environ.pop("HAM_CALL", None)
if os.path.exists(os.path.join(D, "Shack.db")):
    os.remove(os.path.join(D, "Shack.db"))


def grid(lat, lon):                      # an independent Maidenhead calculation, for checking
    lon += 180; lat += 90
    A = "ABCDEFGHIJKLMNOPQR"; a = "abcdefghijklmnopqrstuvwx"
    return (A[int(lon / 20)] + A[int(lat / 10)] + str(int((lon % 20) / 2)) + str(int(lat % 10))
            + a[int((lon % 2) / (2 / 24))] + a[int((lat % 1) / (1 / 24))])


from panelworks.runtime import load_form
f = load_form(os.path.join(D, "shack.json"))
r = {}
say = lambda p, w: (p.stdin.write(w + "\n"), p.stdin.flush())
rows = lambda: f.datHeard.Query("SELECT station, via, info FROM heard ORDER BY id")
alarms = lambda: {e["name"]: e["state"] for e in f.alm.Entries}


def snap(k, **extra):
    r[k] = dict(freq=f.segFreq.Value, top=f.lblFreqTop.Caption, mode=f.lblMode.Caption, rig=f.lblRig.Caption,
                s=f.lblS.Caption, pbs=f.pbS.Value, tx=(f.lblTX.Caption, f.shpTX.FillColor),
                grid=f.lblGrid.Caption, fix=(f.lblFix.Caption, f.shpFix.FillColor), sats=f.lblSats.Caption,
                lat=f.lblLat.Caption, lon=f.lblLon.Caption, tnc=f.lblTNC.Caption, rows=rows(),
                beacon=f.lblBeacon.Caption, alarms=alarms(), nmea=f.lstNmea.List, **extra)


steps = [
    (4000,  lambda: snap("a", call=f.lblCall.Caption, utc=f.lblUTC.Caption)),
    (4500,  lambda: f.cmdBand(1).Click()),                       # 40 m FT8
    (6000,  lambda: (snap("b"), say(rig, "tune 3.5"), f.cmdMode(2).Click())),
    (7500,  lambda: (snap("c"), say(rig, "tx"))),
    (9000,  lambda: (snap("d"), say(rig, "rx"), say(rig, "strong"), say(gps, "garbage"))),
    (10500, lambda: (snap("d2"), say(rig, "weak"))),
    (11000, lambda: (snap("e"), say(tnc, "busy"))),
    (12000, lambda: say(tnc, "bad")),
    (20000, lambda: (snap("f"), f.cmdBeacon.Click())),                       # no HAM_CALL: refused
    (20500, lambda: (snap("g"), os.environ.__setitem__("HAM_CALL", "KK4HFJ"), f.cmdBeacon.Click())),
    (23500, lambda: (snap("h"), say(tnc, "quiet"), say(gps, "goto 44.5876 -75.1701"))),
    (26000, lambda: (snap("i"), say(gps, "lost"), say(rig, "off"))),
    (38000, lambda: (snap("j"), tnc.kill())),
    (42000, lambda: snap("k")),
    (90000, lambda: snap("l")),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(90500, f.root.quit)
f.root.mainloop()
for p in (rig, gps):
    p.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

a = r["a"]
check("the radio's frequency, mode and S meter arrive over CAT", abs(float(a["freq"]) - 14.074) < 1e-9 and a["top"] == "14.074000 MHz"
      and a["mode"] == "DATA-U" and a["rig"] == "Answering" and a["s"].startswith("S") and a["tx"] == ("RX", "gray"),
      {k: a[k] for k in ("freq", "mode", "rig", "s", "tx")})
check("the UTC clock runs; no call set, so the title says Shack", a["utc"].endswith(" UTC") and a["call"] == "Shack",
      (a["utc"], a["call"]))
check("GPS: fix, position, satellites and the grid square", a["fix"] == ("Fix", "lime green") and a["sats"] == "8"
      and a["grid"] == grid(36.16270, -86.78160) == "EM66od" and a["lat"].startswith("36.162"), (a["grid"], a["lat"], a["fix"]))
b = r["b"]
check("the 40 m button tunes the radio to 7.074, DATA-USB", abs(float(b["freq"]) - 7.074) < 1e-9 and b["mode"] == "DATA-U", (b["freq"], b["mode"]))
c = r["c"]
check("turning the dial on the radio shows on the panel; CW button", abs(float(c["freq"]) - 3.5) < 1e-9 and c["mode"] == "CW", (c["freq"], c["mode"]))
d = r["d"]
check("PTT pressed on the radio: TX and a red lamp (the S meter reads 0 while sending); released: RX",
      d["tx"] == ("TX", "red") and d["s"] == "S0" and r["d2"]["tx"] == ("RX", "gray"), (d["tx"], d["s"], r["d2"]["tx"]))
check("a strong station reads S9 plus", r["d2"]["s"].startswith("S9+") and r["d2"]["pbs"] > 150, (r["d2"]["s"], r["d2"]["pbs"]))
e = r["e"]
check("a sentence with a bad checksum is shown raw but ignored", any(l.endswith("*00") for l in e["nmea"])
      and e["grid"] == "EM66od" and e["lat"].startswith("36.162"), (e["grid"], [l for l in e["nmea"] if l.endswith("*00")]))
fr = r["h"]["rows"]
check("packets heard through KISS: station, path and APRS text", len(fr) >= 3
      and any(x["station"] == "DEMO-9" and x["via"] == "WIDE1-1,WIDE2-1" and x["info"].startswith("APRS: !3610.20N")
              for x in fr) and {x["station"] for x in fr} <= {"DEMO-9", "TEST-7", "FAKE-1", "KK4HFJ"}, [x for x in fr if x["station"] == "DEMO-9"][:1])
check("a corrupted frame is ignored, not logged", all(x["station"] in ("DEMO-9", "TEST-7", "FAKE-1", "KK4HFJ") for x in fr), len(fr))
check("beacon refused without HAM_CALL", r["g"]["beacon"].startswith("Set HAM_CALL"), r["g"]["beacon"])
tx = [l for l in tnc_out if l.startswith("Transmit:")]
check("with HAM_CALL, one APRS position goes to the TNC", len(tx) == 1
      and tx[0] == "Transmit: KK4HFJ>APRS,WIDE1-1,WIDE2-1:!3609.76N/08646.90W-PanelWorks shack", tx)
hr = r["h"]["rows"]
check("and comes back through the pretend digipeater", any(x["station"] == "KK4HFJ" and x["via"].startswith("DIGI1*")
      for x in hr), [x for x in hr if x["station"] == "KK4HFJ"])
i = r["i"]
check("the GPS moves: new position, new grid", i["grid"] == grid(44.5876, -75.1701) and i["lat"].startswith("44.587"),
      (i["grid"], grid(44.5876, -75.1701)))
j = r["j"]
check("radio switched off: Silent, then the RigSilent alarm", j["rig"] == "Silent" and j["alarms"].get("RigSilent") == "Active",
      (j["rig"], j["alarms"]))
check("GPS lost: red lamp, Lost; NoFix alarm a minute later", j["fix"] == ("Lost", "red")
      and r["l"]["alarms"].get("NoFix") == "Active", (j["fix"], r["l"]["alarms"]))
check("TNC gone: Lost and TncLost", r["k"]["tnc"] == "Lost" and r["k"]["alarms"].get("TncLost") == "Active",
      (r["k"]["tnc"], r["k"]["alarms"]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
