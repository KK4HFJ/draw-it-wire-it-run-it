# The truck scale's error log (opened with View > Error log, or by clicking the
# red indicator). The entries live in the main form's hidden ListBox, lstErrors:
# this window reads them through f.Owner, the form that opened it.


def Form_Load(f):
    f.lstLog.List = f.Owner.lstErrors.List          # newest first, as the main form keeps them


def cmdClear_Click(f):
    f.Owner.lstErrors.Clear()
    f.lstLog.Clear()


def cmdClose_Click(f):
    f.Unload()
