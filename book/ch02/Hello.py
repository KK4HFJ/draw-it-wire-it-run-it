# Event procedures for Hello.
# Name them Object_Event; each one receives the form as f,
# so f.Label1.Caption = "Hello" works like Me.Label1.Caption.

import time


def cmdGreet_Click(f):
    # runs when cmdGreet is clicked
    f.lblHello.Caption = "Hello, " + f.txtName.Text + "!"


def tmrClock_Timer(f):
    # runs when tmrClock interval elapses
    f.lblClock.Caption = time.strftime("%H:%M:%S")


def chkLamp_Click(f):
    if f.chkLamp.Value == 1:
        f.shpLamp.FillColor = "lime green"
    else:
        f.shpLamp.FillColor = "gray"


def txtName_KeyPress(f, key_ascii):
    if key_ascii == 13:
        f.cmdGreet.Click()
