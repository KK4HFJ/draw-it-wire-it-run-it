# A SegmentDisplay: give it a number, or short text. Past 9999 it can't show the
# number, so it shows dashes; we show -OL- (overload) ourselves.


def cmdUp_Click(f):
    n = (f.segCount.Value if isinstance(f.segCount.Value, (int, float)) else 10000) + 250
    f.segCount.Value = n if n <= 9999 else "-OL-"


def cmdReset_Click(f):
    f.segCount.Value = 0
