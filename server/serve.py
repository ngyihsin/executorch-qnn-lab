"""Serve the course site and run its labs. Standard library only.

It runs any code the page sends, so it listens on 127.0.0.1 only and needs the
random token that it puts in the page. Start it with server/serve.sh.
"""
import hmac
import json
import os
import pathlib
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

ROOT = pathlib.Path(__file__).resolve().parent.parent
HOME = pathlib.Path(os.environ.get("LAB_HOME", pathlib.Path.home() / "qnn-lab"))
WORK = HOME / "work"  # edited copies go here; labs/ never changes
PORT = int(os.environ.get("PORT", 8000))
LIMIT = 300  # seconds for one run
TOKEN = secrets.token_urlsafe(24)
LABS = {p.name for p in (ROOT / "labs").glob("*.py")}
busy = threading.Lock()
current = None


def parse(command):
    """'A=1 python lab.py x' -> (env, argv). This is not a shell."""
    words, env = shlex.split(command), {}
    while words and re.fullmatch(r"[A-Z_]+=.*", words[0]):
        key, _, env[key] = words.pop(0).partition("=")
    if len(words) < 2 or words[0] != "python" or words[1] not in LABS:
        raise ValueError("指令格式：python <練習檔案>.py [參數]")
    return env, words


def kill(proc):
    try:
        os.killpg(proc.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass


class Handler(SimpleHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def __init__(self, *args):
        super().__init__(*args, directory=str(ROOT / "docs"))

    def log_message(self, *args):
        pass

    def host_ok(self):
        # Stops DNS rebinding: another site cannot point its own name at this server.
        host = (self.headers.get("Host") or "").rsplit(":", 1)[0]
        return host in ("localhost", "127.0.0.1") or host.endswith(".app.github.dev")

    def reply(self, code, data, kind="application/json"):
        data = data if isinstance(data, bytes) else json.dumps(data).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if not self.host_ok():
            return self.reply(403, {"error": "host"})
        if self.path.split("?")[0] in ("/", "/index.html"):
            page = (ROOT / "docs/index.html").read_text()
            page = page.replace('name="lab-token" content=""', f'name="lab-token" content="{TOKEN}"')
            return self.reply(200, page.encode(), "text/html")
        return super().do_GET()

    def do_POST(self):
        size = int(self.headers.get("Content-Length") or 0)
        if size > 2_000_000:
            self.close_connection = True
            return self.reply(413, {"error": "too large"})
        body = self.rfile.read(size)
        if not self.host_ok() or not hmac.compare_digest(self.headers.get("X-Lab-Token") or "", TOKEN):
            return self.reply(403, {"error": "請重新載入頁面"})
        if self.path == "/api/stop":
            if current:
                kill(current)
            return self.reply(200, {"ok": True})
        if self.path != "/api/run":
            return self.reply(404, {"error": "not found"})
        try:
            req = json.loads(body)
            env, argv = parse(req["command"])
            files = {n: str(t) for n, t in req.get("files", {}).items() if n in LABS}
        except (ValueError, KeyError, AttributeError) as e:
            return self.reply(400, {"error": str(e)})
        if not busy.acquire(blocking=False):
            return self.reply(409, {"error": "另一個練習正在執行。請等它結束，或按「停止」。"})
        try:
            self.run(env, argv, files)
        finally:
            busy.release()

    def run(self, env, argv, files):
        global current
        WORK.mkdir(parents=True, exist_ok=True)
        for name in LABS:
            if name in files:
                (WORK / name).write_text(files[name])
            else:
                shutil.copy(ROOT / "labs" / name, WORK / name)
        proc = subprocess.Popen(
            argv, cwd=WORK, env={**os.environ, "PYTHONUNBUFFERED": "1", **env}, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, start_new_session=True)
        current = proc
        timer = threading.Timer(LIMIT, kill, [proc])
        timer.start()
        try:
            self.send_response(200)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Transfer-Encoding", "chunked")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            while data := proc.stdout.read1(65536):
                self.chunk(data)
            self.chunk(f"\n[exit {proc.wait()}]".encode())
            self.chunk(b"")
        except (BrokenPipeError, ConnectionResetError):
            self.close_connection = True
        finally:
            timer.cancel()
            kill(proc)
            proc.wait()
            proc.stdout.close()
            current = None

    def chunk(self, data):
        self.wfile.write(b"%x\r\n%s\r\n" % (len(data), data))
        self.wfile.flush()


if __name__ == "__main__":
    print(f"Course site with Run buttons: http://localhost:{PORT}", flush=True)
    try:
        ThreadingHTTPServer(("127.0.0.1", PORT), Handler).serve_forever()
    except KeyboardInterrupt:
        pass
