"""A test for chapter 6's cistern panel, run against the pretend node. Copy it for your own
panels: start the far end (a fake or a simulator), load the form without the designer,
drive it the way a person would, and check what the screen shows.

    Start Mosquitto first (chapter 6), then:   python book\\ch16\\test_cistern.py

It prints PASS or FAIL for each check and exits with 0 only if all passed, so a script
or a scheduled task can run it and act on the result.
"""
import os, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
BOOK = os.path.dirname(HERE)
PORT = os.environ.get("PW_MQTT_PORT", "1883")       # the same variable the panel reads

# 1. The far end: the pretend cistern node, starting at 50 %.
node = subprocess.Popen([sys.executable, os.path.join(BOOK, "ch06", "fake_cistern.py"), "localhost", PORT, "50"],
                        stdout=subprocess.DEVNULL)
time.sleep(1.5)

# 2. The panel itself, loaded without the designer.
from panelworks.runtime import load_form
f = load_form(os.path.join(BOOK, "ch06", "cistern_mqtt.json"))

ok = True
def check(label, cond, detail=""):
    global ok
    ok &= bool(cond)
    print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}")


def wait_until(cond, then, timeout=10.0):
    """Wait for something to be true on the panel, then go on. Never a fixed sleep: a slow
    PC or a busy broker takes longer, and a test that guesses fails for no reason."""
    end = time.time() + timeout
    def poll():
        if cond() or time.time() > end:
            then()
        else:
            f.root.after(200, poll)
    poll()


def level_shown():
    return f.lblLevel.Caption.endswith(" %") and f.lblLevel.Caption != "-- %"


# 3. The steps, each one waiting for the screen before it checks.
def step1():
    check("the level arrives from the node", level_shown(), f.lblLevel.Caption)
    check("the node lamp says online", f.lblNode.Caption == "Node online", f.lblNode.Caption)
    f.cmdPumpOn.Click()                                       # what a person would do
    wait_until(lambda: f.lblPump.Caption == "Pump running", step2)

def step2():
    check("Start: the lamp follows the node's answer", f.lblPump.Caption == "Pump running", f.lblPump.Caption)
    f.cmdPumpOff.Click()
    wait_until(lambda: f.lblPump.Caption == "Pump off", step3)

def step3():
    check("Stop: the pump is off again", f.lblPump.Caption == "Pump off", f.lblPump.Caption)
    f.root.quit()

wait_until(level_shown, step1)
f.root.mainloop()
node.kill()
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)
