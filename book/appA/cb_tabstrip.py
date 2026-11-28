# A TabStrip: controls drawn on each page; Click says which page was left.


def tabMain_Click(f, previous_tab):
    f.lblPage.Caption = f"Left page {previous_tab}, now on {f.tabMain.Tab}"
    if f.tabMain.Tab == 0:
        f.lblStatus.Caption = f"All quiet (alarm at {f.txtLimit.Text})"
