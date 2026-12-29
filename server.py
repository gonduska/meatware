#!/usr/bin/env python3
"""MEATWARE home server. Python 3.8+, no packages needed.

    python3 server.py            then open http://localhost:8080
    python3 server.py --port 9000

Keep index.html in the same folder. Your data goes in meatware-data.json,
with one backup per day in the backups folder (last 30 kept).
There is no password. Run it on your home network, never open to the internet.
"""
import argparse, json, os, socket, threading, time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA, BACKUPS = HERE / "meatware-data.json", HERE / "backups"
LOCK, MAX = threading.Lock(), 50 * 1024 * 1024

# Lets the page open without a connection. Browsers only allow this over https or on localhost.
SW = """const C='meatware-1';
self.addEventListener('install',e=>{e.waitUntil(caches.open(C).then(c=>c.add('./')));self.skipWaiting()});
self.addEventListener('activate',e=>e.waitUntil(self.clients.claim()));
self.addEventListener('fetch',e=>{const u=new URL(e.request.url);
 if(e.request.method!=='GET'||u.pathname.includes('/api/'))return;
 e.respondWith(fetch(e.request).then(r=>{if(r.ok&&e.request.mode==='navigate'){const k=r.clone();caches.open(C).then(c=>c.put('./',k))}return r})
  .catch(()=>caches.match(e.request.mode==='navigate'?'./':e.request).then(r=>r||Response.error())))});"""


def read():
    if not DATA.exists():
        return {"rev": 0, "data": None}
    return json.loads(DATA.read_text("utf-8"))


def write(doc):
    if DATA.exists():
        BACKUPS.mkdir(exist_ok=True)
        today = BACKUPS / time.strftime("meatware-%Y-%m-%d.json")
        if not today.exists():
            today.write_bytes(DATA.read_bytes())
            for old in sorted(BACKUPS.glob("meatware-*.json"))[:-30]:
                old.unlink()
    tmp = DATA.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(doc, f, separators=(",", ":"))
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, DATA)


class H(BaseHTTPRequestHandler):
    def out(self, code, body, kind="application/json"):
        if not isinstance(body, bytes):
            body = (body if isinstance(body, str) else json.dumps(body)).encode()
        self.send_response(code)
        self.send_header("Content-Type", kind + "; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-cache")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        path = self.path.split("?")[0]
        if path in ("/", "/index.html"):
            page = HERE / "index.html"
            if not page.exists():
                return self.out(500, "Put index.html in the same folder as server.py", "text/plain")
            return self.out(200, page.read_bytes(), "text/html")
        if path == "/sw.js":
            return self.out(200, SW, "text/javascript")
        if path == "/api/data":
            if not self.headers.get("X-Meatware"):
                return self.out(403, {"error": "missing header"})
            try:
                with LOCK:
                    return self.out(200, read())
            except ValueError:
                return self.out(500, {"error": "meatware-data.json is damaged. Restore one from backups."})
        self.out(404, {"error": "not found"})

    def do_PUT(self):
        # The custom header stops other websites writing here through your browser.
        if self.path != "/api/data" or not self.headers.get("X-Meatware"):
            return self.out(403, {"error": "refused"})
        size = int(self.headers.get("Content-Length") or 0)
        if not 0 < size <= MAX:
            return self.out(413, {"error": "bad size"})
        try:
            data = json.loads(self.rfile.read(size))
            if not isinstance(data, dict) or not isinstance(data.get("sessions"), dict):
                raise ValueError
        except ValueError:
            return self.out(400, {"error": "bad data"})
        with LOCK:
            try:
                rev = read()["rev"]
            except ValueError:
                return self.out(500, {"error": "damaged data file"})
            if self.headers.get("If-Match") != str(rev):
                return self.out(409, {"rev": rev})
            write({"rev": rev + 1, "data": data})
        self.out(200, {"rev": rev + 1})

    def log_message(self, *a):
        pass


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--port", type=int, default=8080)
    ap.add_argument("--host", default="0.0.0.0", help="use 127.0.0.1 to allow this computer only")
    a = ap.parse_args()
    srv = ThreadingHTTPServer((a.host, a.port), H)
    print(f"MEATWARE is running.\n  This computer:  http://localhost:{a.port}")
    if a.host == "0.0.0.0":
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            s.connect(("192.0.2.1", 9))
            print(f"  Phone, same wifi:  http://{s.getsockname()[0]}:{a.port}")
            s.close()
        except OSError:
            pass
    print("Ctrl+C stops it.")
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        pass
