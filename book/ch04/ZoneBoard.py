# ZoneBoard: a control array of zone lamps, grown at run time.
# PanelWorks book, chapter 4.

ZONES = 8          # shpZone(0) is drawn in the designer; Form_Load adds the rest


def Form_Load(f):
    for i in range(1, ZONES):
        lamp = f.shpZone.Load(i)                     # a hidden copy of shpZone(0)
        lamp.Left = f.shpZone(i - 1).Left + 48
        lamp.Visible = True
        label = f.lblZone.Load(i)
        label.Left = f.lblZone(i - 1).Left + 48
        label.Caption = f"Z{i + 1}"
        label.Visible = True
    count(f)


def shpZone_Click(f, index):                         # one procedure for all eight
    lamp = f.shpZone(index)
    lamp.FillColor = "gray" if lamp.FillColor == "lime green" else "lime green"
    count(f)


def set_zones(f, states):
    """states is a list of True/False, one per zone."""
    for lamp, on in zip(f.shpZone, states):
        lamp.FillColor = "lime green" if on else "gray"
    count(f)


def count(f):
    lit = sum(1 for lamp in f.shpZone if lamp.FillColor == "lime green")
    f.lblCount.Caption = f"{lit} on"


def cmdAllOn_Click(f):  set_zones(f, [True] * ZONES)
def cmdAllOff_Click(f): set_zones(f, [False] * ZONES)
def cmdOdd_Click(f):    set_zones(f, [i % 2 == 0 for i in range(ZONES)])   # Z1, Z3, Z5, Z7
