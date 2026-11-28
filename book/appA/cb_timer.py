# A Timer as a stopwatch: Enabled starts and stops it; Timer fires every Interval ms.
import time

w = {"start": 0.0, "kept": 0.0}


def cmdGo_Click(f):
    if f.tmrWatch.Enabled:
        f.tmrWatch.Enabled = False
        w["kept"] += time.monotonic() - w["start"]
        f.cmdGo.Caption = "Start"
    else:
        w["start"] = time.monotonic()
        f.tmrWatch.Enabled = True
        f.cmdGo.Caption = "Stop"


def tmrWatch_Timer(f):
    f.lblTime.Caption = f"{w['kept'] + time.monotonic() - w['start']:.1f} s"


def cmdReset_Click(f):
    w["kept"], w["start"] = 0.0, time.monotonic()
    f.lblTime.Caption = "0.0 s"
