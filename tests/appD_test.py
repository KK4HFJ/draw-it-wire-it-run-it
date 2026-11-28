"""Appendix D: the pretend thermostat and its panel. The protocol answers as documented;
the panel reads the reports, sets the set point, shows a refusal, survives garbage, and
says so when the device goes quiet."""
import os, socket, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "appD")
PORT = "17100"
dev = subprocess.Popen([sys.executable, "-u", os.path.join(D, "fake_thermostat.py"), PORT],
                       stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
time.sleep(1.0)
say = lambda w: (dev.stdin.write(w + "\n"), dev.stdin.flush())

# 1. The protocol, straight from a socket, as you'd check any fake before a panel sees it.
s = socket.create_connection(("127.0.0.1", int(PORT)), timeout=3)
fh = s.makefile("rw", newline="\n")
def ask(q):
    fh.write(q + "\n"); fh.flush()
    while True:
        line = fh.readline().strip()
        if not line.startswith("T=") or q == "T?" and " " not in line:
            return line
proto = {q: ask(q) for q in ("T?", "S?", "H?", "SET 99", "SET 72", "S?", "FOO")}
s.close()

# 2. The panel.
os.environ["THERMO_PORT"] = f"socket://127.0.0.1:{PORT}"
from panelworks.runtime import load_form
f = load_form(os.path.join(D, "thermostat.json"))
r = {}
steps = [
    (3000, lambda: r.update(a=(f.lblTemp.Caption, f.lblHeat.Caption))),
    (3100, lambda: (setattr(f.txtSet, "Text", "95"), f.cmdSet.Click())),
    (3800, lambda: r.update(b=f.lblLink.Caption)),
    (3900, lambda: (setattr(f.txtSet, "Text", "68"), f.cmdSet.Click())),
    (4600, lambda: r.update(c=f.lblLink.Caption)),
    (4700, lambda: say("garbage")),
    (5400, lambda: r.update(d=(f.lblLink.Caption, f.ser1.PortOpen))),
    (5500, lambda: say("dead")),
    (13500, lambda: r.update(e=f.lblLink.Caption)),
    (13600, lambda: say("ok")),
    (16500, lambda: r.update(g=f.lblTemp.Caption)),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(17000, f.root.quit)
f.root.mainloop()
dev.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])
check("protocol: T?, S?, H?", proto["T?"].startswith("T=") and proto["S?"] in ("S=70", "S=72") and proto["H?"] in ("H=0", "H=1"), proto)
check("protocol: SET out of range refused, in range accepted", proto["SET 99"] == "ERR range" and proto["SET 72"] == "OK", proto)
check("protocol: unknown command", proto["FOO"] == "ERR unknown", proto["FOO"])
check("the panel reads the 2-s reports", r["a"][0].endswith(" °F") and r["a"][0] != "--.- °F" and r["a"][1] in ("Heat on", "Heat off"), r["a"])
check("a set point the device refuses is shown as its words", r["b"] == "The thermostat said: ERR range", r["b"])
check("a good one is accepted", r["c"] == "Set point changed", r["c"])
check("garbage is shown, not believed, and the port stays open", r["d"][0].startswith("Didn't understand") and r["d"][1] is True, r["d"])
check("a dead device: the panel says it's gone quiet", r["e"] == "No report for over 6 s", r["e"])
check("back to normal: readings again", r["g"].endswith(" °F"), r["g"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
