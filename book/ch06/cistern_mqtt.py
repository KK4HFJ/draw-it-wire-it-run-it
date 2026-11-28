# Event procedures for CisternMQTT (PanelWorks book, chapter 6).
# The labels, progress bar, chart, lamps and buttons need no code: see their
# subscribe and publish entries in the Connections tab. This code only draws the
# tank, works out gallons, and keeps the event log.

import json
import time

GALLONS = 1500
LOW = 20


def draw(f, level):
    p = f.picTank
    p.Cls()
    p.Line(8, 0, 78, 100, "gray30", box=True, width=3)
    if level > 0:
        p.Line(10, 0, 76, level, box=True, fill="#d64545" if level < LOW else "#3b82f6")
    for mark in (25, 50, 75):
        p.Line(78, mark, 84, mark, "gray30")
        p.Print(str(mark), 86, mark, anchor="w")


def Form_Load(f):
    f.picTank.Scale(0, 105, 110, -2)
    draw(f, 0)


def mqtt1_MessageArrived(f, topic, payload, retained):
    if topic == "home/cistern/telemetry":
        try:
            level = float(json.loads(payload)["level"])
        except (ValueError, KeyError, TypeError):
            return                                   # a message we don't understand
        draw(f, level)
        f.lblGal.Caption = f"{GALLONS * level / 100:,.0f} of {GALLONS:,} gallons"
        f.lblLevel.ForeColor = "firebrick" if level < LOW else "black"
    elif topic == "home/cistern/event" and not retained:
        f.lstEvents.AddItem(time.strftime("%H:%M:%S  ") + payload, 0)


def mqtt1_Connected(f):
    f.lstEvents.AddItem(time.strftime("%H:%M:%S  ") + "Connected to the broker", 0)


def mqtt1_Disconnected(f):
    f.lstEvents.AddItem(time.strftime("%H:%M:%S  ") + "Lost the broker; retrying", 0)


def mqtt1_Error(f, message):
    f.lstEvents.AddItem(time.strftime("%H:%M:%S  ") + message, 0)
