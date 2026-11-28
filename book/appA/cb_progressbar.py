# A ProgressBar: Value from 0 to Max. No events: code or a binding sets it.


def cmdFill_Click(f):
    f.pbTank.Value = min(f.pbTank.Value + 10, f.pbTank.Max)
    f.lblTank.Caption = f"{f.pbTank.Value:.0f} %"
