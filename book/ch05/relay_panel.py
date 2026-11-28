# Event procedures for RelayPanel (PanelWorks book, chapter 5).
# The check boxes ask; the lamps show what the board says it did.

import json
import time

updating = False     # True while we set check boxes from the board's report


def log(f, text):
    f.lstLog.AddItem(time.strftime("%H:%M:%S  ") + text, 0)   # newest on top
    if f.lstLog.ListCount > 100:
        f.lstLog.RemoveItem(100)


def chkRelay_Click(f, index):          # one procedure for all four boxes
    if updating:          # we changed the box ourselves; don't echo it back
        return
    state = "ON" if f.chkRelay(index).Value == 1 else "OFF"
    f.ser1.Output = f"R{index} {state}"


def cmdAllOff_Click(f):
    f.ser1.Output = "ALL OFF"


def tmrPing_Timer(f):
    if f.ser1.PortOpen:
        f.ser1.Output = "PING"        # keeps the board's watchdog fed


def ser1_DataArrival(f, line):
    global updating
    if line.startswith("{"):
        try:
            state = json.loads(line)
        except ValueError:
            return                     # half a line after a reset; the next one will do
        updating = True
        try:
            for n in f.chkRelay.Indexes:           # 1, 2, 3, 4
                on = state.get(f"r{n}") == 1
                f.shpRelay(n).FillColor = "lime green" if on else "gray"
                if f.chkRelay(n).Value != int(on):
                    f.chkRelay(n).Value = int(on)
        finally:
            updating = False
    elif line:
        log(f, line)                   # ERR ... and WATCHDOG


def ser1_Connected(f):
    f.shpLink.FillColor = "lime green"
    f.lblLink.Caption = "On " + f.ser1.DeviceName
    f.ser1.Output = "STATUS"


def ser1_Disconnected(f):
    f.shpLink.FillColor = "red"
    f.lblLink.Caption = "Unplugged - waiting..."
    for lamp in f.shpRelay:
        lamp.FillColor = "gray"


def ser1_Error(f, message):
    f.lblLink.Caption = message


def Form_Unload(f):
    if f.ser1.PortOpen:
        f.ser1.Output = "ALL OFF"     # leave nothing running when the panel closes
