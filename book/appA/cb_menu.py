# Menus: each item is an object with a Click. Checked is yours to change.


def mnuViewBig_Click(f):
    f.mnuViewBig.Checked = not f.mnuViewBig.Checked
    f.lblMode.FontSize = 20 if f.mnuViewBig.Checked else 12
    f.lblMode.Caption = "Big text" if f.mnuViewBig.Checked else "Normal view"


def mnuFileExit_Click(f):
    f.Unload()
