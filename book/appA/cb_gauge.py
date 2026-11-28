# A Gauge with zones, driven by a Slider so you can watch the needle move.


def Form_Load(f):
    f.gauPsi.Value = f.sldPsi.Value


def sldPsi_Change(f):
    f.gauPsi.Value = f.sldPsi.Value
