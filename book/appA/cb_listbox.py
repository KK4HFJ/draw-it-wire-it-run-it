# A ListBox: AddItem, ListIndex, Text and RemoveItem.


def Form_Load(f):
    for job in ("Check the cistern", "Grease the pump", "Clean the filter"):
        f.lstJobs.AddItem(job)


def cmdAdd_Click(f):
    if f.txtJob.Text.strip():
        f.lstJobs.AddItem(f.txtJob.Text.strip())
        f.txtJob.Clear()


def lstJobs_Click(f):
    f.lblPicked.Caption = f.lstJobs.Text


def cmdDone_Click(f):
    if f.lstJobs.ListIndex >= 0:
        f.lstJobs.RemoveItem(f.lstJobs.ListIndex)
        f.lblPicked.Caption = ""
