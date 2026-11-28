"""
fake_n8n.py - stands in for the chapter 9 n8n workflow, when you have no n8n.

    python fake_n8n.py               listens on http://localhost:5678/webhook/pumphouse-alarm

It does what pumphouse-alarms.workflow.json does: reads each Alarm, Clear and Ack
the panel sends, "emails" critical alarms (it prints them instead), and answers the
panel with {"set": {"lblN8n.Caption": "n8n: ..."}}. If PANEL_KEY is set, a request
without the matching X-Panel-Key header gets 403, as n8n's Header Auth would give.
Uses only Python's own libraries.
"""
import json
import os
import sys
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 5678
KEY = os.environ.get("PANEL_KEY", "")


class Workflow(BaseHTTPRequestHandler):
    def do_POST(self):
        if self.path.rstrip("/") != "/webhook/pumphouse-alarm":
            return self.answer(404, {"message": "The requested webhook is not registered."})
        if KEY and self.headers.get("X-Panel-Key") != KEY:
            return self.answer(403, {"message": "Authorization data is wrong!"})
        body = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))) or b"{}")
        last = json.loads(body.get("values", {}).get("alm1.LastJson") or "{}")
        event, name = body.get("event"), (body.get("args") or ["?"])[0]
        value = "" if last.get("value") is None else f" ({last['value']})"
        text = f"{event} {name}: {last.get('message', '')}{value}"
        urgent = event == "Alarm" and last.get("priority") == 1
        print(f"{time.strftime('%H:%M:%S')}  {text}" + ("   -> emailed" if urgent else ""), flush=True)
        reply = f"n8n: {event} {name} logged at {time.strftime('%H:%M')}" + (", emailed" if urgent else "")
        self.answer(200, {"set": {"lblN8n.Caption": reply}})

    def answer(self, code, data):
        out = json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(out)))
        self.end_headers()
        self.wfile.write(out)

    def log_message(self, *a):
        pass


print(f"Pretend n8n on http://localhost:{PORT}/webhook/pumphouse-alarm (Ctrl+C to stop)", flush=True)
HTTPServer(("127.0.0.1", PORT), Workflow).serve_forever()
