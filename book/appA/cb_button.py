# A CommandButton: count the presses, and switch it off after five.

presses = {"n": 0}


def cmdPress_Click(f):
    presses["n"] += 1
    f.lblCount.Caption = f"Pressed {presses['n']} times"
    if presses["n"] >= 5:
        f.cmdPress.Enabled = False
        f.cmdPress.Caption = "That's enough"
