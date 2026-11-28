# A Label: a caption set from code, and a Click that changes it.
import time

state = {"h24": True}


def tmrTick_Timer(f):
    f.lblClock.Caption = time.strftime("%H:%M:%S" if state["h24"] else "%I:%M:%S %p")


def lblClock_Click(f):
    state["h24"] = not state["h24"]
    tmrTick_Timer(f)                # show the change now, not in a second
