# Tank: a slider stands in for a level sensor; the tank is drawn in a PictureBox.
# PanelWorks book, chapter 4.

GALLONS = 1500        # full tank
LOW = 20              # % at which the water turns red


def draw(f, level):
    p = f.picTank
    p.Cls()
    p.Line(8, 0, 78, 100, "gray30", box=True, width=3)                # the tank walls
    colour = "#d64545" if level < LOW else "#3b82f6"
    if level > 0:
        p.Line(10, 0, 76, level, box=True, fill=colour)                # the water
    for mark in (25, 50, 75):                                          # scale ticks
        p.Line(78, mark, 84, mark, "gray30")
        p.Print(str(mark), 86, mark, anchor="w")
    p.Print(f"{level:.0f}%", 43, level + 2 if level < 85 else level - 8, anchor="s")


def show(f, level):
    draw(f, level)
    f.lblLevel.Caption = f"{level:.0f} %"
    f.lblLevel.ForeColor = "firebrick" if level < LOW else "black"
    f.lblGal.Caption = f"{GALLONS * level / 100:,.0f} of {GALLONS:,} gallons"
    f.pbLevel.Value = level


def Form_Load(f):
    f.picTank.Scale(0, 105, 110, -2)     # x 0..110 across; y runs from -2 at the bottom up to 105 at the top
    show(f, f.sldLevel.Value)


def sldLevel_Scroll(f):                  # while dragging
    show(f, f.sldLevel.Value)


def sldLevel_Change(f):                  # let go, or code set Value
    show(f, f.sldLevel.Value)


def picTank_MouseDown(f, x, y):          # x, y arrive in the box's own units
    f.sldLevel.Value = max(0, min(100, round(y)))   # setting Value fires Change, which redraws


def tmrPlot_Timer(f):
    f.chtLevel.Value = f.sldLevel.Value  # one point a second on the chart
