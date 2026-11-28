# A PictureBox: Scale sets your own units, then Line, Print and Circle draw in them.
# Click reports where, in the same units.

RAIN = [0.2, 0.0, 0.6, 1.1, 0.3, 0.0, 0.4]
DAYS = "MTWTFSS"


def Form_Load(f):
    p = f.picBars
    p.Scale(0, 1.3, 7, -0.15)                # x: days 0..7; y: inches, 0 at the bottom
    p.Line(0, 0, 7, 0, "gray40")
    for i, inch in enumerate(RAIN):
        p.Line(i + 0.15, 0, i + 0.85, inch, box=True, fill="#3b82f6")
        p.Print(DAYS[i], i + 0.5, -0.02, anchor="n")
    p.Circle(3.5, 1.1, 0.12, "red")          # the wettest day


def picBars_Click(f, x, y):
    day = int(x)
    if 0 <= day < 7:
        f.lblClick.Caption = f"Day {day + 1}: {RAIN[day]} in"
