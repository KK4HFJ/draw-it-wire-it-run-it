# A Shape as a lamp: FillColor is the whole trick. It has a Click too.


def shpLamp_Click(f):
    on = f.shpLamp.FillColor != "lime green"
    f.shpLamp.FillColor = "lime green" if on else "gray"
    f.lblLamp.Caption = "On" if on else "Off: click the lamp"
