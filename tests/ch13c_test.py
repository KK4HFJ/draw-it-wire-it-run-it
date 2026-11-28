"""Chapter 13: the Transmitting alarm. The pretend FT-991A stays in TX for over three minutes;
the alarm must not fire early and must fire after delay=180. Takes about 3.5 minutes."""
import os, subprocess, sys, time, threading
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch13")
RIG, GPS, TNC = 17113, 17114, 17115


def start(name, port):
    p = subprocess.Popen([sys.executable, "-u", os.path.join(D, name), str(port)], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    threading.Thread(target=lambda: [None for _ in p.stdout], daemon=True).start()
    return p


procs = [start("fake_rig.py", RIG), start("fake_gps.py", GPS), start("fake_tnc.py", TNC)]
rig = procs[0]
time.sleep(1.0)
os.environ.update(RIG_PORT=f"socket://127.0.0.1:{RIG}", GPS_PORT=f"socket://127.0.0.1:{GPS}",
                  TNC_PORT=f"socket://127.0.0.1:{TNC}")
os.environ.pop("HAM_CALL", None)

from panelworks.runtime import load_form
f = load_form(os.path.join(D, "shack.json"))
say = lambda w: (rig.stdin.write(w + "\n"), rig.stdin.flush())
state = lambda: {e["name"]: e["state"] for e in f.alm.Entries}.get("Transmitting")
r = {}

steps = [
    (4000,   lambda: say("tx")),                                    # PTT held on the radio
    (6000,   lambda: r.__setitem__("start", (f.lblTX.Caption, state()))),
    (170000, lambda: r.__setitem__("early", state())),             # 2 min 44 s of TX
    (190000, lambda: r.__setitem__("late", state())),              # 3 min 4 s of TX
    (191000, lambda: say("rx")),
    (196000, lambda: r.__setitem__("after", (f.lblTX.Caption, state()))),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(197000, f.root.quit)
f.root.mainloop()
for p in procs:
    p.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

check("PTT on the radio shows TX, no alarm yet", r["start"][0] == "TX" and r["start"][1] != "Active", r["start"])
check("still quiet after 2 min 44 s of TX", r["early"] != "Active", r["early"])
check("Transmitting alarm after 3 minutes", r["late"] == "Active", r["late"])
check("PTT released: RX", r["after"][0] == "RX", r["after"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
