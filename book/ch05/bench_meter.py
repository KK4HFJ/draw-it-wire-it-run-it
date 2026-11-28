# Event procedures for BenchMeter (PanelWorks book, chapter 5).
# The readings need no code at all: see ser1's Fill and datLog's LogFields.


def cmdExport_Click(f):
    path = f.datLog.ExportCSV()
    f.MsgBox(f"Saved {path}", "Export")


def ser1_Connected(f):
    f.lblLink.Caption = "On " + f.ser1.DeviceName


def ser1_Disconnected(f):
    f.lblLink.Caption = "Unplugged - waiting..."


def ser1_Error(f, message):
    f.lblLink.Caption = message
