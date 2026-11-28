# Event procedures for Thermostat (PanelWorks book, Appendix D): a panel for the pretend
# thermostat, read as a serial device over socket://. Set THERMO_PORT=COM5 for a real one.
import re, time

last = {"heard": 0.0}
REPORT = re.compile(r"^T=(-?\d+(?:\.\d+)?) S=(\d+) H=([01])$")


def ser1_DataArrival(f, line):
    line = line.strip()
    m = REPORT.match(line)
    if m:                                      # the report it sends every 2 s
        last["heard"] = time.monotonic()
        f.lblTemp.Caption = f"{float(m.group(1)):.1f} °F"
        heat = m.group(3) == "1"
        f.shpHeat.FillColor = "orange" if heat else "gray"
        f.lblHeat.Caption = "Heat on" if heat else "Heat off"
    elif line == "OK":
        f.lblLink.Caption = "Set point changed"
    elif line.startswith("ERR"):
        f.lblLink.Caption = "The thermostat said: " + line
    else:
        f.lblLink.Caption = "Didn't understand: " + line[:30]


def cmdSet_Click(f):
    f.ser1.SendLine("SET " + f.txtSet.Text.strip())


def tmrQuiet_Timer(f):
    if last["heard"] and time.monotonic() - last["heard"] > 6:
        f.lblLink.Caption = "No report for over 6 s"
