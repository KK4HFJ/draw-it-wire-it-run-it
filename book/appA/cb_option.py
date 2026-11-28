# OptionButtons: one of a set. Each has its own Click; one procedure does the work.


def show(f):
    for name, word in (("optOff", "off"), ("optLow", "on low"), ("optHigh", "on high")):
        if f[name].Value:
            f.lblFan.Caption = "Fan " + word


def optOff_Click(f): show(f)
def optLow_Click(f): show(f)
def optHigh_Click(f): show(f)
