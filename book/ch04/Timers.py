# Timers: a one-shot delay and a countdown. PanelWorks book, chapter 4.

total = 0          # seconds the countdown started with
left = 0           # seconds remaining


# ---- one-shot: open the valve, close it again 3 seconds later ----------------

def cmdPrime_Click(f):
    f.shpValve.FillColor = "orange"
    f.lblValve.Caption = "Valve open"
    f.cmdPrime.Enabled = False
    f.tmrPrime.Enabled = True          # never time.sleep(3) here: the window would freeze


def tmrPrime_Timer(f):
    f.tmrPrime.Enabled = False         # switch itself off: it only fires once
    f.shpValve.FillColor = "gray"
    f.lblValve.Caption = "Valve closed"
    f.cmdPrime.Enabled = True


# ---- countdown ---------------------------------------------------------------

def show(f):
    f.lblLeft.Caption = f"{left // 60:02d}:{left % 60:02d}"
    f.pbLeft.Value = 100 * left / total if total else 0


def cmdGo_Click(f):
    global total, left
    try:
        total = left = int(float(f.txtMin.Text) * 60)
    except ValueError:
        f.txtMin.BackColor = "misty rose"
        return
    f.txtMin.BackColor = "white"
    f.pbLeft.Max = 100
    show(f)
    f.tmrCount.Enabled = True
    f.cmdGo.Enabled = False
    f.cmdCancel.Enabled = True


def cmdCancel_Click(f):
    f.tmrCount.Enabled = False
    f.cmdGo.Enabled = True
    f.cmdCancel.Enabled = False


def tmrCount_Timer(f):
    global left
    left -= 1
    show(f)
    if left <= 0:
        cmdCancel_Click(f)
        f.lblLeft.Caption = "Done!"
        f.root.bell()                  # the PC's beep
