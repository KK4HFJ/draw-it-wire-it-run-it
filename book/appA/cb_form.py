# The form: Form_Load, MsgBox, Unload, Form_Unload.
import time


def Form_Load(f):
    f.lblStarted.Caption = "Started at " + time.strftime("%H:%M:%S")


def cmdAbout_Click(f):
    f.MsgBox("A PanelWorks form. Its folder is " + f.AppPath, "About")


def cmdQuit_Click(f):
    f.Unload()                      # Form_Unload runs first


def Form_Unload(f):
    print("Closing at", time.strftime("%H:%M:%S"))
