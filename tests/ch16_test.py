"""Chapter 16: the reader's test template (book/ch16/test_cistern.py) runs as printed, against
a real Mosquitto: all pass with the node, and it fails (exit 1) when the node isn't there."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
T = os.path.join(HERE, "..", "book", "ch16", "test_cistern.py")
PORT = "18816"
broker = subprocess.Popen(["mosquitto", "-p", PORT], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)
env = dict(os.environ, PW_MQTT_PORT=PORT)
t0 = time.time()
good = subprocess.run([sys.executable, T], env=env, capture_output=True, text=True, timeout=60)
took = time.time() - t0
# Now break it: a node that never answers commands stands in for a dead one. Simplest: no broker.
broker.terminate(); broker.wait()
bad = subprocess.run([sys.executable, T], env=env, capture_output=True, text=True, timeout=90)

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:300])
lines = [l for l in good.stdout.splitlines() if l.startswith(("PASS", "FAIL"))]
check("the template passes all 4 checks against the pretend node", good.returncode == 0 and len(lines) == 4
      and all(l.startswith("PASS") for l in lines), good.stdout[-400:] + good.stderr[-300:])
check("it waits for the screen, not the clock: done in under 20 s", took < 20, f"{took:.1f} s")
check("with no broker it fails, exits 1, and says which check", bad.returncode == 1 and "FAIL  the level arrives" in bad.stdout,
      bad.stdout[-300:])
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
