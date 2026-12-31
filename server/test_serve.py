"""Check a running server: python3 server/test_serve.py [port]"""
import json
import pathlib
import re
import sys
import threading
import time
import urllib.error
import urllib.request

BASE = f"http://localhost:{sys.argv[1] if len(sys.argv) > 1 else 8000}"
LABS = pathlib.Path(__file__).resolve().parent.parent / "labs"
token = re.search(r'lab-token" content="(.+?)"', urllib.request.urlopen(BASE).read().decode())[1]


def post(path, data, **headers):
    h = {"X-Lab-Token": token, **{k.replace("_", "-"): v for k, v in headers.items()}}
    req = urllib.request.Request(BASE + path, json.dumps(data).encode(), h)
    try:
        r = urllib.request.urlopen(req)
        return r.status, r.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


def check(name, ok, info=""):
    print("PASS" if ok else "FAIL", name, "" if ok else str(info)[-1500:])
    failed.append(name) if not ok else None


failed = []
run = {"command": "python lab_a_lowering.py SM8650"}
check("no token", post("/api/run", run, X_Lab_Token="x")[0] == 403)
check("wrong host", post("/api/run", run, Host="evil.example")[0] == 403)
check("not a lab", post("/api/run", {"command": "python /etc/passwd"})[0] == 400)
check("shell text is not run", post("/api/run", {"command": "bash -c id"})[0] == 400)
r = post("/api/run", run)
check("lab A", "socModel = 57" in r[1] and "[exit 0]" in r[1], r)
r = post("/api/run", {"command": "python lab_b_runtime.py"})
check("lab B uses lab A output", "native_call_erf.out" in r[1] and "[exit 0]" in r[1], r)
code = (LABS / "lab_a_lowering.py").read_text().replace("torch.erf(torch.relu(self.conv(x)))", "torch.relu(self.conv(x))")
r = post("/api/run", {**run, "files": {"lab_a_lowering.py": code}})
check("edited code runs", "aten.erf" not in r[1] and "[exit 0]" in r[1], r)
slow = {"command": "python lab1_export.py", "files": {"lab1_export.py": "import time\ntime.sleep(60)"}}
out = []
t = threading.Thread(target=lambda: out.append(post("/api/run", slow)))
t.start()
time.sleep(1)
check("one run at a time", post("/api/run", run)[0] == 409)
post("/api/stop", {})
t.join(10)
check("stop", out and "[exit -9]" in out[0][1], out)
sys.exit(bool(failed))
