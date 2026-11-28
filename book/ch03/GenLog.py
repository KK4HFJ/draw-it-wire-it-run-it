# Event procedures for GenLog: a generator run-hours and service log.
# PanelWorks book, chapter 3.

import json
import os
import sys
import time
from tkinter import messagebox

# Beside the form when run from PanelWorks; beside GenLog.exe when built with Make EXE.
if getattr(sys, "frozen", False):
    HERE = os.path.dirname(sys.executable)
else:
    HERE = os.path.dirname(os.path.abspath(__file__))
SETTINGS = os.path.join(HERE, "GenLog-settings.json")
OIL_INTERVAL = 50.0            # hours between oil changes (check your engine's manual)
BURN = {"Light": 0.30, "Medium": 0.50, "Heavy": 0.75}   # rough gal/h; measure your own
SPEED = 1                      # 1 = real time; 3600 makes every tick an hour (testing)

running = False
hours = 0.0                    # total run hours, kept between runs
oil_due_at = OIL_INTERVAL      # run-hours reading when the oil is next due
fuel_used = 0.0                # gallons since fuel was last added
load = "Light"


# ---- helpers (they show under (General) in the Code window) -------------------

def log(f, text):
    f.lstLog.AddItem(time.strftime("%m-%d %H:%M  ") + text, 0)
    if f.lstLog.ListCount > 200:
        f.lstLog.RemoveItem(200)


def show(f):
    f.lblHours.Caption = f"Run hours: {hours:.1f}"
    f.lblFuel.Caption = f"Fuel used: {fuel_used:.1f} gal"
    left = oil_due_at - hours
    if left <= 0:
        f.lblOilDue.Caption = f"Oil change OVERDUE by {-left:.1f} h"
        f.lblOilDue.ForeColor = "red"
    elif left <= 5:
        f.lblOilDue.Caption = f"Oil change due in {left:.1f} h"
        f.lblOilDue.ForeColor = "dark orange"
    else:
        f.lblOilDue.Caption = f"Oil change due in {left:.1f} h"
        f.lblOilDue.ForeColor = "black"


def set_running(f, on):
    global running
    running = on
    f.cmdStart.Enabled = not on
    f.cmdStop.Enabled = on
    f.lblState.Caption = "RUNNING" if on else "STOPPED"
    f.shpRun.FillColor = "lime green" if on else "gray"


def oil_changed(f):
    global oil_due_at
    oil_due_at = hours + OIL_INTERVAL
    log(f, f"Oil changed at {hours:.1f} h")
    show(f)


# ---- the form ------------------------------------------------------------------

def Form_Load(f):
    global hours, oil_due_at, fuel_used
    if os.path.exists(SETTINGS):
        with open(SETTINGS) as fh:
            s = json.load(fh)
        hours = s.get("hours", 0.0)
        oil_due_at = s.get("oil_due_at", OIL_INTERVAL)
        fuel_used = s.get("fuel_used", 0.0)
    show(f)
    log(f, f"Panel opened at {hours:.1f} h")


def Form_Unload(f):
    with open(SETTINGS, "w") as fh:
        json.dump({"hours": hours, "oil_due_at": oil_due_at, "fuel_used": fuel_used}, fh)


# ---- run ----------------------------------------------------------------------

def cmdStart_Click(f):
    set_running(f, True)
    log(f, f"Started, {load.lower()} load")


def cmdStop_Click(f):
    set_running(f, False)
    log(f, f"Stopped at {hours:.1f} h")


def tmrRun_Timer(f):
    global hours, fuel_used
    if running:
        step = SPEED / 3600.0               # hours that passed this tick
        hours += step
        fuel_used += step * BURN[load]
        show(f)


# ---- load (the three OptionButtons are one group because they share a Frame) ---

def set_load(f, name):
    global load
    load = name
    if running:
        log(f, f"Load now {name.lower()}")


def optLight_Click(f):  set_load(f, "Light")
def optMedium_Click(f): set_load(f, "Medium")
def optHeavy_Click(f):  set_load(f, "Heavy")


# ---- service and fuel ---------------------------------------------------------

def cmdOilDone_Click(f):
    if messagebox.askyesno("Oil change", "Record an oil change now?", parent=f.root):
        oil_changed(f)


def cmdFuel_Click(f):
    global fuel_used
    try:
        gallons = float(f.txtFuel.Text)
    except ValueError:
        f.txtFuel.BackColor = "misty rose"
        return
    f.txtFuel.BackColor = "white"
    f.txtFuel.Text = ""
    log(f, f"Added {gallons:.1f} gal (used {fuel_used:.1f} since last fill)")
    fuel_used = 0.0
    show(f)


def txtFuel_KeyPress(f, key_ascii):
    if key_ascii == 13:
        f.cmdFuel.Click()


# ---- menus --------------------------------------------------------------------

def export_log(path):
    with open(path, "w") as fh:
        fh.write("entry\n")
        for line in reversed(lines):       # oldest first
            fh.write(f'"{line}"\n')


lines = []                                 # filled by mnuFileExport_Click


def mnuFileExport_Click(f):
    global lines
    lines = list(f.lstLog.List)
    path = os.path.join(HERE, "GenLog-export.csv")
    export_log(path)
    f.MsgBox(f"Saved {len(lines)} entries to\n{path}", "Export")


def mnuFileExit_Click(f):
    f.Unload()


def mnuViewService_Click(f):
    f.mnuViewService.Checked = not f.mnuViewService.Checked
    f.fraService.Visible = f.mnuViewService.Checked


def mnuHelpAbout_Click(f):
    f.MsgBox("Generator Run Log\nPanelWorks book, chapter 3", "About")
