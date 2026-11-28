"""Chapter 15: the House panel in kiosk mode on an 800 x 480 screen (a private Xvfb, as on
the Pi touch display). Full screen; the close message ignored; a crash restarts it;
Ctrl+Shift+Q closes it for good. Needs python-xlib (XTest) for the key presses."""
import os, signal, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(HERE, "..", "book", "ch15")
DISPLAY = ":77"

xvfb = subprocess.Popen(["Xvfb", DISPLAY, "-screen", "0", "800x480x24", "-nolisten", "tcp"],
                        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(1.0)
env = dict(os.environ, DISPLAY=DISPLAY, PANELWORKS_KIOSK_DELAY="1", PW_MQTT_PORT="18899", NUT_PORT="13599",
           PW_WEB_PORT="18098", PANELWORKS_PIN="4321")
sup = subprocess.Popen([sys.executable, "-m", "panelworks", os.path.join(D, "house.json"), "--kiosk", "--mcp", "none"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, env=env, text=True)

from Xlib import X, XK, display, protocol
from Xlib.ext import xtest
dpy = display.Display(DISPLAY)


def child():
    try:
        kids = subprocess.run(["pgrep", "-P", str(sup.pid)], capture_output=True, text=True).stdout.split()
    except Exception:
        return None
    for k in kids:
        try:
            if b"PANELWORKS_KIOSK_CHILD=1" in open(f"/proc/{k}/environ", "rb").read():
                return int(k)
        except OSError:
            pass
    return None


def panel_window():
    def walk(w):
        try:
            if w.get_wm_name() == "House":
                return w
        except Exception:
            pass
        for c in w.query_tree().children:
            found = walk(c)
            if found:
                return found
    return walk(dpy.screen().root)


def key(*names):
    codes = [dpy.keysym_to_keycode(XK.string_to_keysym(n)) for n in names]
    for c in codes:
        xtest.fake_input(dpy, X.KeyPress, c)
    for c in reversed(codes):
        xtest.fake_input(dpy, X.KeyRelease, c)
    dpy.sync()


def wait_for(fn, secs):
    end = time.time() + secs
    while time.time() < end:
        v = fn()
        if v:
            return v
        time.sleep(0.25)
    return None


r = {}
first = wait_for(child, 15)
win = wait_for(panel_window, 15)
time.sleep(2.0)
if win:
    g = win.get_geometry()
    root_xy = win.translate_coords(dpy.screen().root, 0, 0)
    r["geom"] = (g.width, g.height, -root_xy.x, -root_xy.y)
    # what a window manager sends for Alt+F4 or the close button
    wm_protocols = dpy.intern_atom("WM_PROTOCOLS")
    ev = protocol.event.ClientMessage(window=win, client_type=wm_protocols,
                                      data=(32, [dpy.intern_atom("WM_DELETE_WINDOW"), X.CurrentTime, 0, 0, 0]))
    win.send_event(ev); dpy.sync()
time.sleep(2.0)
r["after_close"] = child()
if first:
    os.kill(first, signal.SIGKILL)                  # a crash
second = wait_for(lambda: (c := child()) and c != first and c, 15)
time.sleep(3.0)
win2 = wait_for(panel_window, 10)
if win2:
    win2.set_input_focus(X.RevertToParent, X.CurrentTime); dpy.sync()
    time.sleep(0.5)
key("Control_L", "Shift_L", "Q")
try:
    code = sup.wait(timeout=15)
except subprocess.TimeoutExpired:
    code = None
    sup.kill()
out = sup.stdout.read()
xvfb.kill()

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])

check("the kiosk starts the panel as a child process", first, first)
check("full screen on the 800 x 480 display, at the top left", r.get("geom") == (800, 480, 0, 0), r.get("geom"))
check("the close message (Alt+F4, the X button) is ignored", r.get("after_close") == first, (r.get("after_close"), first))
check("a crash: the panel starts again by itself", second and second != first, (first, second))
check("the restart is logged", "starting it again in 1 s" in out, out.strip().splitlines()[-3:])
check("Ctrl+Shift+Q closes it for good (exit 0, no restart)", code == 0 and "not restarting" in out, (code, out.strip().splitlines()[-1:]))
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
