# Hello2: chapter 2's panel with three improvements.

import time

blink_on = False      # form-level: remembered between timer ticks


def greeting():
    hour = time.localtime().tm_hour
    if hour < 12:
        return "Good morning"
    elif hour < 18:
        return "Good afternoon"
    return "Good evening"


def cmdGreet_Click(f):
    f.lblHello.Caption = f"{greeting()}, {f.txtName.Text}!"


def txtName_Change(f):
    # no name, no greeting: the button is only live when there's text
    f.cmdGreet.Enabled = f.txtName.Text.strip() != ""


def txtName_KeyPress(f, key_ascii):
    if key_ascii == 13:
        f.cmdGreet.Click()          # does nothing while the button is disabled


def tmrClock_Timer(f):
    f.lblClock.Caption = time.strftime("%H:%M:%S")


def chkLamp_Click(f):
    f.shpLamp.FillColor = "lime green" if f.chkLamp.Value == 1 else "gray"


def chkBlink_Click(f):
    f.tmrBlink.Enabled = f.chkBlink.Value == 1
    if not f.tmrBlink.Enabled:
        chkLamp_Click(f)            # put the lamp back to what the box says


def tmrBlink_Timer(f):
    global blink_on
    blink_on = not blink_on
    f.shpLamp.FillColor = "orange" if blink_on else "gray"
