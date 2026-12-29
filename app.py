"""python app.py  ->  http://127.0.0.1:8765   Runs on this computer only. Photos are never sent anywhere."""
import json, sys, threading, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from finder.service import ROOT, Service, unpack
PORT = 8765; LOCK = threading.Lock(); S: Service


class H(BaseHTTPRequestHandler):
    def _out(self, body, kind="application/json", code=200):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

    def _local(self):      # other websites open in the same browser must not reach this server
        hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}; o = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (o is None or o.split("://")[-1] in hosts)

    def do_GET(self):
        if not self._local(): return self._out(dict(error="local use only"), code=403)
        p = self.path.split("?")[0]
        if p == "/": return self._out((ROOT / "web/index.html").read_bytes(), "text/html; charset=utf-8")
        if p == "/api/catalog": return self._out(S.catalog())
        if p == "/api/unsure": return self._out(S.unsure())
        if p == "/api/demo": return self._out((ROOT / "data/demo.json").read_bytes())
        if p == "/api/corrections": return self._out(S.corrections.all())
        for pre, folder, kind in (("/data/refs/", ROOT / "data/refs", "image/png"), ("/photos/", S.dir / "photos", "application/octet-stream")):
            f = folder / Path(p).name
            if p.startswith(pre) and f.is_file(): return self._out(f.read_bytes(), kind)
        self._out(dict(error="not found"), code=404)

    def do_POST(self):
        if not self._local() or "application/json" not in self.headers.get("Content-Type", ""): return self._out(dict(error="local use only"), code=403)
        n = int(self.headers.get("Content-Length", 0))
        if n > 130_000_000: return self._out(dict(error="Those photos are too large."), code=413)
        try:
            d = json.loads(self.rfile.read(n) or b"{}")
            with LOCK: self._out(self._do(self.path, d))
        except (ValueError, KeyError, OSError) as e: self._out(dict(error=str(e) or "Bad request"), code=400)
        except Exception: traceback.print_exc(); self._out(dict(error="Something went wrong. Details are in the terminal window."), code=500)

    def _do(self, p, d):
        if p == "/api/search": return S.search(unpack(d.get("images")), d.get("text", ""))
        if p == "/api/listings": return S.add_listing(d, unpack(d.get("images")))
        if p == "/api/listings/remove": S.remove_listing(d["id"]); return {}
        if p == "/api/item": return S.item(d["id"])
        if p == "/api/compare": return S.compare(d["target"], d.get("want", ()))
        if p == "/api/reject": return S.corrections.reject(d["item"], d["reason"], d["photos"], d.get("note", ""), d.get("verdict", ""))
        if p == "/api/always-check": return S.corrections.set_always_check(d["id"], d["on"])
        if p == "/api/undo": S.corrections.undo(d["id"]); return {}
        raise ValueError("Unknown request")

    def log_message(self, *a): pass


if __name__ == "__main__":
    print("Loading reference cards..."); S = Service()
    print(f"Ready: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    if "--no-browser" not in sys.argv: threading.Timer(.5, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
    ThreadingHTTPServer(("127.0.0.1", PORT), H).serve_forever()
