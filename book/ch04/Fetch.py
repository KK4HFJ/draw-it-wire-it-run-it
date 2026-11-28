# Fetch: slow work on a background thread, results back on the window's thread.
# PanelWorks book, chapter 4.

import threading
import time
import urllib.request


def show_result(f, text, seconds):
    # runs on the window's thread (via f.post), so touching controls is safe
    f.lblResult.Caption = text
    f.lblStatus.Caption = f"Fetched in {seconds:.1f} s"
    f.cmdFetch.Enabled = True


def show_error(f, message):
    f.lblResult.Caption = ""
    f.lblStatus.Caption = "Failed: " + message
    f.cmdFetch.Enabled = True


def cmdFetch_Click(f):
    url = f.txtUrl.Text.strip()
    f.cmdFetch.Enabled = False
    f.lblStatus.Caption = "Fetching..."

    def work():                          # runs on its own thread: no controls in here
        t0 = time.time()
        try:
            text = urllib.request.urlopen(url, timeout=10).read().decode().strip()
        except Exception as e:
            f.post(show_error, f, str(e))
            return
        f.post(show_result, f, text, time.time() - t0)

    threading.Thread(target=work, daemon=True).start()
