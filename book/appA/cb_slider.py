# A Slider: Change fires when the value changes, by mouse, keys or code.


def sldSet_Change(f):
    f.lblSet.Caption = f"Heat to {f.sldSet.Value:.0f} °F"
