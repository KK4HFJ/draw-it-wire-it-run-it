# A TextBox: convert as you type (Change), and clear on Enter (KeyPress 13).


def txtF_Change(f):
    try:
        c = (float(f.txtF.Text) - 32) * 5 / 9
        f.lblC.Caption = f"= {c:.1f} °C"
    except ValueError:
        f.lblC.Caption = "" if not f.txtF.Text.strip() else "not a number"


def txtF_KeyPress(f, key_ascii):
    if key_ascii == 13:
        f.txtF.Clear()
