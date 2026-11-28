"""Chapter 10: Claude's side of the panel, through a real MCP client.

The chapter 9 pump house runs as an MCP server (HTTP), with real Mosquitto and the
pretend node. A real MCP ClientSession makes exactly the tool calls the chapter shows,
and every result is saved to /tmp/ch10_transcript.json for the text to quote.
Then the form Claude saved, with the code Claude would write, is run again, and the
stdio transport (Claude Desktop's) is checked too. Works on a scratch copy of the
chapter 9 files, so the book's own files are never changed."""
import asyncio, json, os, shutil, signal, subprocess, sys, tempfile, time
HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "..", "book", "ch09")
WORK = tempfile.mkdtemp(prefix="ch10-")
for f in ("pumphouse.json", "pumphouse.py"):
    shutil.copy(os.path.join(SRC, f), WORK)
FORM = os.path.join(WORK, "pumphouse.json")
PORT, MCP_PORT = 18844, 8771
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client
from mcp.client.stdio import stdio_client, StdioServerParameters

conf = tempfile.NamedTemporaryFile("w", suffix=".conf", delete=False)
conf.write(f"listener {PORT} 127.0.0.1\nallow_anonymous true\n"); conf.close()
broker = subprocess.Popen(["mosquitto", "-c", conf.name], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(0.8)
node = subprocess.Popen([sys.executable, os.path.join(SRC, "fake_pumphouse.py"), "localhost", str(PORT)],
                        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, text=True)
say = lambda w: (node.stdin.write(w + "\n"), node.stdin.flush())
# n8n deliberately pointed at a port nobody answers: the webhook_status session
env = {**os.environ, "PW_MQTT_PORT": str(PORT), "N8N_WEBHOOK_BASE": "http://127.0.0.1:5699/webhook/"}


def start_panel(port):
    import socket
    p = subprocess.Popen(["xvfb-run", "-a", sys.executable, "-m", "panelworks", FORM, "--mcp", "http",
                          "--port", str(port)], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                         start_new_session=True)
    t0 = time.time()
    while time.time() - t0 < 30:                 # wait for the MCP port to open
        try:
            socket.create_connection(("127.0.0.1", port), 0.5).close()
            return p
        except OSError:
            time.sleep(0.3)
    raise SystemExit("panel didn't start its MCP server")


transcript = []


async def tool(s, tool_name, **args):
    r = await s.call_tool(tool_name, args, read_timeout_seconds=200)
    sc = r.structured_content
    if sc:
        out = sc.get("result", sc)
    else:
        def parse(text):
            try:
                return json.loads(text)           # simple results arrive as JSON text: true, 2, "Acked"
            except (TypeError, ValueError):
                return text
        items = [parse(c.text) for c in (r.content or [])]
        out = items[0] if len(items) == 1 else (items if items else None)   # a list comes as several items
    transcript.append({"tool": tool_name, "args": args, "result": out, "error": bool(r.is_error)})
    return out


async def session(url, fn):
    async with streamable_http_client(url) as streams:
        async with ClientSession(streams[0], streams[1]) as s:
            await s.initialize()
            return await fn(s)


r = {}


async def part1(s):
    tools = await s.list_tools()
    r["tools"] = sorted(t.name for t in tools.tools)
    r["objects"] = await tool(s, "list_objects")
    # "How's the pump house?"
    r["readings"] = {k: await tool(s, "get_property", object=o, property=p) for k, (o, p) in {
        "psi": ("segPsi", "Value"), "room": ("segRoom", "Value"), "freezer": ("segFreezer", "Value"),
        "mains": ("lblMains", "Caption"), "node": ("lblNode", "Caption"), "summary": ("alm1", "Summary")}.items()}
    # "Tell me when an alarm goes off" ... and a pipe bursts
    say("leak")
    t0 = time.time()
    r["waited"] = await tool(s, "wait_for_event", object="alm1", event="Alarm", timeout_seconds=120)
    r["wait_s"] = round(time.time() - t0)
    r["entries"] = await tool(s, "get_property", object="alm1", property="Entries")
    # "Acknowledge it"
    name = r["waited"]["args"][0]
    r["ack"] = await tool(s, "call_method", object="alm1", method="Ack", args=[name])
    r["state"] = await tool(s, "call_method", object="alm1", method="State", args=[name])
    say("ok")
    # "Why isn't n8n getting my alarms?"
    r["webhooks"] = await tool(s, "webhook_status")
    r["mqtt"] = await tool(s, "mqtt_status")
    # "Add a quiet switch next to Export log, and save"
    r["add"] = await tool(s, "add_object", name="chkQuiet", type="CheckBox",
                          properties={"Caption": "Quiet: critical only", "Left": 250, "Top": 546,
                                      "Width": 190, "Height": 24})
    r["move"] = await tool(s, "set_property", object="lblN8n", property="Left", value=450)
    await tool(s, "set_property", object="lblN8n", property="Width", value=315)
    r["saved"] = await tool(s, "save_form")
    r["types"] = await tool(s, "control_types")
    r["events"] = await tool(s, "get_events", since_seq=0)


panel = start_panel(MCP_PORT)
time.sleep(3)
asyncio.run(session(f"http://127.0.0.1:{MCP_PORT}/mcp", part1))
os.killpg(panel.pid, signal.SIGTERM); panel.wait()     # the panel and its xvfb, so the form's lock is freed
time.sleep(2)

# What Claude (in Claude Code) writes into the code file for the new checkbox
code = '''

def chkQuiet_Click(f):
    # Quiet: only critical alarms go to Telegram; otherwise critical and high
    f.alm1.NotifyPriority = 1 if f.chkQuiet.Value == 1 else 2
'''
open(os.path.join(WORK, "pumphouse.py"), "a").write(code)
saved = json.load(open(FORM))


async def part2(s):
    r["described"] = await tool(s, "get_property", object="chkQuiet", property="Caption")
    r["before"] = await tool(s, "get_property", object="alm1", property="NotifyPriority")
    await tool(s, "set_property", object="chkQuiet", property="Value", value=1)
    r["after"] = await tool(s, "get_property", object="alm1", property="NotifyPriority")
    r["events2"] = await tool(s, "get_events", since_seq=0)


panel = start_panel(MCP_PORT + 1)
time.sleep(2)
asyncio.run(session(f"http://127.0.0.1:{MCP_PORT + 1}/mcp", part2))
os.killpg(panel.pid, signal.SIGTERM); panel.wait()
time.sleep(2)


# Claude Desktop's way: stdio
async def part3():
    params = StdioServerParameters(command="xvfb-run", args=["-a", sys.executable, "-m", "panelworks", FORM,
                                                              "--mcp", "stdio"], env=env)
    async with stdio_client(params) as (rd, wr):
        async with ClientSession(rd, wr) as s:
            await s.initialize()
            r["stdio"] = await tool(s, "get_property", object="lblLogT", property="Caption")
asyncio.run(part3())

for p in (node, broker):
    p.kill()
json.dump({"r": r, "transcript": transcript}, open("/tmp/ch10_transcript.json", "w"), indent=1, default=str)

ok = True
def check(label, cond, detail=""):
    global ok; ok &= bool(cond); print(f"{'PASS' if cond else 'FAIL'}  {label}  {detail}"[:230])

check("all the tools are offered", {"describe_form", "get_property", "set_property", "call_method", "fire_event",
      "get_events", "wait_for_event", "add_object", "save_form", "webhook_status"} <= set(r["tools"]), r["tools"])
check("list_objects names every control", r["objects"].get("alm1") == "Alarms" and r["objects"].get("segPsi") == "SegmentDisplay", len(r["objects"]))
rd = r["readings"]
check("readings: pressure, temperatures, mains, node, summary", float(rd["psi"]) > 35 and rd["mains"] == "On" and rd["summary"] == "No alarms", rd)
check("wait_for_event returns the alarm when it happens", r["waited"] and r["waited"]["object"] == "alm1" and r["waited"]["args"][0] in ("LowPressure", "NoPressure"), (r["waited"], r["wait_s"]))
check("Ack through call_method; State says Acked", r["ack"] is True and r["state"] == "Acked", (r["ack"], r["state"]))
check("webhook_status shows the failures and why", r["webhooks"]["failed"] >= 1 and "refused" in str(r["webhooks"].get("last_error", "")).lower(), {k: r["webhooks"].get(k) for k in ("sent", "ok", "failed", "last_error")})
check("mqtt_status: connected", r["mqtt"].get("connected") is True, {k: r["mqtt"].get(k) for k in ("broker", "connected")})
check("add_object + save_form: the checkbox is in the saved form", "chkQuiet" in saved["objects"] and saved["objects"]["lblN8n"]["Left"] == 450, saved["objects"].get("chkQuiet"))
check("the saved form still has its code file and connections", saved.get("code") == "pumphouse.py" and "webhook" in saved["objects"]["alm1"] and "subscribe" in saved["objects"]["segPsi"])
check("reopened: the new checkbox's code works", r["before"] == 2 and r["after"] == 1, (r["before"], r["after"]))
check("stdio transport (Claude Desktop) answers too", r["stdio"] == "Alarm log", r["stdio"])
print("ALL PASS" if ok else "SOME FAILED")
