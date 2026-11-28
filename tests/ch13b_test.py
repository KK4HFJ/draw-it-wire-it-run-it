"""Chapter 13, the sketch: fake_esp32_rig.ino compiled for the PC (tests/host) and connected
to the shack panel through a pseudo-terminal, so the panel opens it as a real serial port
(/dev/pts/N), as it would an ESP32 on USB. BOOT (SIGUSR1, held 1.5 s) is the radio's PTT."""
import os, pty, signal, subprocess, sys, tty
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch13")
HOST = os.path.join(HERE, "host")
exe = "/tmp/fake_esp32_rig"
subprocess.check_call([os.path.join(HOST, "build_sketch.sh"), os.path.join(D, "fake_esp32_rig", "fake_esp32_rig.ino"),
                       exe, os.path.join(HOST, "libs")])
master, slave = pty.openpty()
tty.setraw(slave)                                   # a plain serial line: no echo, no line editing
port = os.ttyname(slave)
board = subprocess.Popen([exe], env={**os.environ, "FAKE_CONSOLE_FD": str(master), "FAKE_BOOT_MS": "1500"},
                         pass_fds=(master,), stderr=subprocess.DEVNULL)
os.environ.update(RIG_PORT=port, GPS_PORT="socket://127.0.0.1:9", TNC_PORT="socket://127.0.0.1:9")
if os.path.exists(os.path.join(D, "Shack.db")):
    os.remove(os.path.join(D, "Shack.db"))

from panelworks.runtime import load_form
f = load_form(os.path.join(D, "shack.json"))
r = {}
snap = lambda k: r.__setitem__(k, (f.segFreq.Value, f.lblMode.Caption, f.lblS.Caption, f.lblTX.Caption, f.lblRig.Caption))
steps = [
    (2500, lambda: (snap("a"), f.cmdBand(4).Click())),             # 15 m
    (3500, lambda: (snap("b"), f.cmdMode(1).Click())),             # USB
    (4500, lambda: (snap("c"), board.send_signal(signal.SIGUSR1))),
    (5200, lambda: snap("d")),
    (7000, lambda: (snap("e"), f.rig.Write("XX;"))),               # a command it doesn't know
    (7600, lambda: (snap("f"), board.kill())),
    (12000, lambda: snap("g")),
]
for at, fn in steps:
    f.root.after(at, fn)
f.root.after(12500, f.root.quit)
f.root.mainloop()
board.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

check(f"the sketch answers CAT over a serial port ({port})", abs(float(r["a"][0]) - 14.074) < 1e-9
      and r["a"][1] == "DATA-U" and r["a"][4] == "Answering" and r["a"][2].startswith("S"), r["a"])
check("15 m button: FA021074000; sets it", abs(float(r["b"][0]) - 21.074) < 1e-9, r["b"])
check("USB button: MD02;", r["c"][1] == "USB", r["c"])
check("BOOT held = the radio's PTT: TX, S meter 0", r["d"][3] == "TX" and r["d"][2] == "S0", r["d"])
check("released: RX again", r["e"][3] == "RX", r["e"])
check("an unknown command gets ?; and the panel says Confused", r["f"][4] == "Confused", r["f"])
check("board unplugged: Silent", r["g"][4] == "Silent", r["g"])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
