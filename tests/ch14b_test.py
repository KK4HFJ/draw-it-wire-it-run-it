"""Chapter 14, the sketches, compiled for the PC (tests/host) and connected to the weighbridge
panel through a pseudo-terminal, as an ESP32 on USB would be:
  fake    fake_esp32_scale.ino: BOOT brings the next truck; a typed weight goes straight on
  hx711   hx711_scale_head.ino: the load cell's pounds come from a file; BOOT zeroes it"""
import os, pty, signal, subprocess, sys, tempfile, tty
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch14")
HOST = os.path.join(HERE, "host")

if len(sys.argv) == 1:
    ok = all([subprocess.call([sys.executable, "-u", __file__, p]) == 0 for p in ("fake", "hx711")])
    print("ALL PASS" if ok else "SOME FAILED")
    sys.exit(0 if ok else 1)

phase = sys.argv[1]
sketch = {"fake": "fake_esp32_scale", "hx711": "hx711_scale_head"}[phase]
exe = f"/tmp/{sketch}"
subprocess.check_call([os.path.join(HOST, "build_sketch.sh"), os.path.join(D, sketch, sketch + ".ino"), exe,
                       os.path.join(HOST, "libs")])
master, slave = pty.openpty()
tty.setraw(slave)
load = tempfile.NamedTemporaryFile("w", suffix=".lb", delete=False)
load.write("0.15"); load.close()                    # the hx711 phase: 0.15 lb on it at power-up
set_load = lambda lb: open(load.name, "w").write(str(lb))
board = subprocess.Popen([exe], env={**os.environ, "FAKE_CONSOLE_FD": str(master), "FAKE_BOOT_MS": "300",
                                     "FAKE_HX711_FILE": load.name}, pass_fds=(master,), stderr=subprocess.DEVNULL)
type_in = lambda text: os.write(slave, text.encode())   # typed at the board, as in the Serial Monitor
if os.path.exists(os.path.join(D, "truck_scale.db")):
    os.remove(os.path.join(D, "truck_scale.db"))

import panelworks.runtime as rt
rt.Form.m_MsgBox = lambda self, prompt, title=None, *a, **k: None
spec_port = os.ttyname(slave)
f = rt.load_form(os.path.join(D, "truck_scale.json"))
f.ser1.Port = spec_port                               # the book: set Port to the board's COM port
r = {}
snap = lambda k: r.__setitem__(k, (f.segWeight.Value, f.lblState.Caption, f.cmdIn.Enabled))
press = lambda: board.send_signal(signal.SIGUSR1)
if phase == "fake":
    steps = [(2500, lambda: (snap("a"), press())),                        # a loaded truck drives on
             (3000, lambda: snap("b")),
             (8000, lambda: (snap("c"), setattr(f.txtPlate, "Text", "BENCH1"), f.cmdIn.Click(), press())),
             (13000, lambda: (snap("d"), press())),                       # back empty
             (18000, lambda: (snap("e"), setattr(f.lstYard, "ListIndex", 0), f.cmdOut.Click())),
             (18500, lambda: (r.__setitem__("t", f.datTickets.Query("SELECT gross, tare, net FROM tickets")),
                              type_in("130000\n"))),
             (24000, lambda: snap("f"))]
else:
    steps = [(2500, lambda: (snap("a"), set_load(4.27))),                 # a 4.12 lb toy truck on the 0.15 lb tray
             (4500, lambda: snap("b")),
             (5500, lambda: (snap("c"), set_load(0.15))),
             (7500, lambda: (snap("d"), set_load(0.65), press())),       # a 0.5 lb dish added, then BOOT
             (9500, lambda: (snap("e"), set_load(13.0))),                 # 130,000 "lb": overload
             (11500, lambda: snap("f"))]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(steps[-1][0] + 500, f.root.quit)
f.root.mainloop()
board.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  [{phase}] {label}  {detail}"[:300])

if phase == "fake":
    check(f"empty platform over a serial port ({spec_port}): 0, stable", float(r["a"][0]) == 0 and r["a"][1] == "stable", r["a"])
    check("BOOT: a loaded truck drives on, in motion", r["b"][1] == "in motion: wait", r["b"])
    check("settles: stable, Weigh IN offered", r["c"][1] == "stable" and r["c"][2] and float(r["c"][0]) > 30000, r["c"])
    t = r["t"]
    check("weighed in, out empty: a ticket with net = gross - tare", len(t) == 1 and t[0]["net"] == t[0]["gross"] - t[0]["tare"]
          and t[0]["tare"] >= 24000 and t[0]["net"] >= 8000, t)
    check("130000 typed at the board: -OL-, OVERLOAD", r["f"][0] == "-OL-" and r["f"][1] == "OVERLOAD", r["f"])
else:
    check("powered up with a 0.15 lb tray on it: zeroed, 0", float(r["a"][0]) == 0 and r["a"][1] == "stable", r["a"])
    check("a 4.12 lb toy truck: 41,200 lb, stable, Weigh IN offered", float(r["b"][0]) == 41200 and r["b"][1] == "stable"
          and r["b"][2], r["b"])
    check("off again: 0", float(r["d"][0]) == 0, r["d"])
    check("BOOT zeroes what's on it now (the dish)", float(r["e"][0]) == 0, r["e"])
    check("13 lb on the bench: 130,000 lb, OVERLOAD", r["f"][0] == "-OL-" and r["f"][1] == "OVERLOAD", r["f"])
sys.exit(0 if ok else 1)
