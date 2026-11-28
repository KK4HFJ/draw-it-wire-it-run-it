# Event procedures for House (PanelWorks book, chapter 15): a wall panel for the
# Raspberry Pi touch display, 800 x 480. The cistern and garden need no code: see
# the subscribe and publish entries. This code keeps the clock and puts the UPS
# into words.

import time

WORDS = {"OL": "on mains", "OB": "on battery", "LB": "LOW BATTERY", "CHRG": "charging",
         "DISCHRG": "discharging", "RB": "replace battery"}


def tmrClock_Timer(f):
    f.lblClock.Caption = time.strftime("%a %H:%M")


def nut1_StatusChange(f, old, new):
    if f.nut1.OnBattery:
        f.shpMains.FillColor = "red" if f.nut1.LowBattery else "orange"
        f.lblMains.Caption = "On battery"
    else:
        f.shpMains.FillColor = "lime green"
        f.lblMains.Caption = "Mains OK"
    f.lblUps.Caption = ", ".join(WORDS.get(w, w) for w in new.split())


def nut1_DataArrival(f, values):
    if "runtime" in values:
        f.lblRuntime.Caption = f"About {float(values['runtime']):.0f} min on battery"


def nut1_Disconnected(f):
    f.shpMains.FillColor = "gray"
    f.lblMains.Caption = "No UPS"
    f.lblRuntime.Caption = ""
    f.lblUps.Caption = ""
