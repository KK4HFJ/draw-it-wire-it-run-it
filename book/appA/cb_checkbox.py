# A CheckBox: Value is 0 or 1, and Click fires when it changes.

RAIN_IN = 0.5


def chkMetric_Click(f):
    if f.chkMetric.Value == 1:
        f.lblRain.Caption = f"Rain today: {RAIN_IN * 25.4:.1f} mm"
    else:
        f.lblRain.Caption = f"Rain today: {RAIN_IN:.2f} in"
