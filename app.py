"""python app.py  ->  http://127.0.0.1:8765   Runs on this computer only. Photos are never sent anywhere."""
import json, os, sys, threading, traceback, webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from base64 import b64decode
from pathlib import Path
from urllib.parse import unquote
from zipfile import BadZipFile
from finder import backup, sheets
from finder.service import ROOT, Service, unpack
WEB = {"/favicon.ico": "image/x-icon", "/look.css": "text/css; charset=utf-8", "/library.css": "text/css; charset=utf-8", "/fonts/gabarito.woff2": "font/woff2", "/shell.js": "text/javascript; charset=utf-8", "/core.js": "text/javascript; charset=utf-8", "/library.js": "text/javascript; charset=utf-8", "/review.js": "text/javascript; charset=utf-8", "/guide.css": "text/css; charset=utf-8", "/guide.js": "text/javascript; charset=utf-8", "/contribute.js": "text/javascript; charset=utf-8", "/scan.js": "text/javascript; charset=utf-8", "/clues.js": "text/javascript; charset=utf-8", "/reader.js": "text/javascript; charset=utf-8",
       "/reader/ort.wasm.min.js": "text/javascript; charset=utf-8", "/reader/ort-wasm-simd-threaded.mjs": "text/javascript; charset=utf-8", "/reader/ort-wasm-simd-threaded.wasm": "application/wasm", "/reader/find.onnx": "application/octet-stream", "/reader/read.onnx": "application/octet-stream", "/reader/letters.txt": "text/plain; charset=utf-8"}
PROFILE = {"/api/sheet", "/api/marks", "/api/mark", "/api/photo", "/api/photo/earlier", "/api/binder", "/api/binder/remove", "/api/review", "/api/profile", "/api/profile/remove", "/api/restore", "/api/restore/without-photos"}
# The page may only load from and talk to this server, so nothing on it could send a collection elsewhere, and no other site can show it in a frame.
POLICY = "default-src 'none'; script-src 'self' 'unsafe-inline' 'wasm-unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; font-src 'self'; connect-src 'self' data:; base-uri 'none'; form-action 'none'; frame-ancestors 'none'"
PORT = 8765; LOCK, BOOK, OFFERED, LOOK = threading.Lock(), threading.Lock(), threading.Lock(), threading.Lock(); S: Service


class H(BaseHTTPRequestHandler):
    def _out(self, body, kind="application/json", code=200, name=None):
        b = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code); self.send_header("Content-Type", kind); self.send_header("Content-Length", str(len(b))); self.send_header("X-Content-Type-Options", "nosniff"); self.send_header("Cache-Control", "no-store")
        for k, v in (("Cross-Origin-Resource-Policy", "same-origin"), ("Referrer-Policy", "no-referrer"), ("Content-Security-Policy", POLICY)): self.send_header(k, v)
        if name: self.send_header("Content-Disposition", f'attachment; filename="{name}"')
        self.end_headers(); self.wfile.write(b)

    def _local(self):      # other websites open in the same browser must not reach this server
        hosts = {f"127.0.0.1:{PORT}", f"localhost:{PORT}"}; o = self.headers.get("Origin")
        return self.headers.get("Host") in hosts and (o is None or o.split("://")[-1] in hosts)

    def do_GET(self):
        if not self._local(): return self._out(dict(error="local use only"), code=403)
        try: self._get()
        except ConnectionError: pass            # the browser closed the page before the answer was sent
        except (ValueError, OSError) as e: self._out(dict(error=str(e) or "Bad request"), code=400)
        except Exception: traceback.print_exc(); self._out(dict(error="Something went wrong. Details are in the terminal window."), code=500)

    def _get(self):
        p = self.path.split("?")[0]
        if p == "/": return self._out((ROOT / "web/index.html").read_bytes(), "text/html; charset=utf-8")
        if p in WEB: return self._out((ROOT / "web" / p[1:]).read_bytes(), WEB[p])
        if p == "/api/profiles":
            with BOOK: return self._out(S.profiles.all())
        if p == "/api/backup":              # every profile and photo in one file, which the website can bring in
            with BOOK: b = backup.make(S.profiles)
            return self._out(b, "application/json", name=backup.filename())
        if p == "/api/display":
            try: b = S.display.raw(unquote(self.path.partition("?id=")[2]))
            except (KeyError, OSError): return self._out(dict(error="not found"), code=404)
            return self._out(b, "image/webp")
        if p == "/api/reference":           # the owner's private pictures, for this computer only
            try: b = S.library.raw(unquote(self.path.partition("?id=")[2]))
            except (KeyError, ValueError, OSError, BadZipFile): return self._out(dict(error="not found"), code=404)
            return self._out(b, "image/png" if b[:4] == b"\x89PNG" else "image/jpeg")
        if p == "/api/catalog": return self._out(S.catalog())
        if p == "/api/looks":
            with LOOK: return self._out(S.looks_state())
        if p == "/api/guides": return self._out((ROOT / "data/guides.json").read_bytes())
        if p == "/api/unsure": return self._out(S.unsure())
        if p == "/api/demo": return self._out((ROOT / "data/demo.json").read_bytes())
        if p == "/api/contributions":
            with OFFERED: return self._out(S.contributions.all())
        if p.startswith("/contributed/"):
            try: return self._out(S.contributions.picture(*p.split("/")[2:4]), "image/jpeg")
            except (TypeError, ValueError, OSError): return self._out(dict(error="not found"), code=404)
        if p == "/api/corrections": return self._out(S.corrections.all())
        for pre, folder, kind in (("/data/refs/", ROOT / "data/refs", "image/png"), ("/mine/", S.dir / "collection-photos", "image/jpeg"), ("/photos/", S.dir / "photos", "application/octet-stream")):
            f = folder / Path(p).name
            if p.startswith(pre) and f.is_file(): return self._out(f.read_bytes(), kind)
        self._out(dict(error="not found"), code=404)

    def do_POST(self):
        if not self._local() or "application/json" not in self.headers.get("Content-Type", ""): return self._out(dict(error="local use only"), code=403)
        n = self.headers.get("Content-Length", "0"); n = int(n) if n.isdigit() else -1
        if n < 0: return self._out(dict(error="Bad request"), code=400)
        if n > (1_000_000_000 if self.path.startswith("/api/restore") else 130_000_000): return self._out(dict(error="That file is too large."), code=413)
        try:
            try: d = json.loads(self.rfile.read(n) or b"{}")
            except (ValueError, RecursionError): raise ValueError("That file is not a backup from this app." if self.path.startswith("/api/restore") else "Bad request") from None
            with BOOK if self.path in PROFILE else OFFERED if self.path.startswith("/api/contribut") else LOCK: r = self._do(self.path, d)     # saving to a collection must not wait for a photo search
            self._out(r)
        except ConnectionError: pass
        except (ValueError, KeyError, OSError) as e: self._out(dict(error=str(e) or "Bad request") | (dict(code=e.code) if hasattr(e, "code") else {}), code=400)
        except Exception: traceback.print_exc(); self._out(dict(error="Something went wrong. Details are in the terminal window."), code=500)

    def _do(self, p, d):
        if p == "/api/search": return S.search(unpack(d.get("images")), d.get("text", ""))
        if p == "/api/looks": return S.look(unpack(d.get("images")))
        if p == "/api/listings": return S.add_listing(d, unpack(d.get("images")))
        if p == "/api/listings/remove": S.remove_listing(d["id"]); return {}
        if p == "/api/item": return S.item(d["id"])
        if p == "/api/compare": return S.compare(d["target"], d.get("want", ()))
        if p == "/api/reject": return S.corrections.reject(d["item"], d["reason"], d["photos"], d.get("note", ""), d.get("verdict", ""))
        if p == "/api/always-check": return S.corrections.set_always_check(d["id"], d["on"])
        if p == "/api/undo": S.corrections.undo(d["id"]); return {}
        if p == "/api/mark": return S.profiles.mark(d)
        if p == "/api/marks": return S.profiles.marks(d)
        if p == "/api/sheet": return sheets.read(b64decode(d["file"].split(",", 1)[-1], validate=True))
        if p == "/api/photo": return S.profiles.photo(d, unpack(d.get("images")))
        if p == "/api/photo/earlier": return S.profiles.earlier(d)
        if p == "/api/binder": return S.profiles.binder(d)
        if p == "/api/binder/remove": return S.profiles.remove_binder(d)
        if p == "/api/review": return S.profiles.review(d)
        if p in ("/api/restore", "/api/restore/without-photos"): return backup.restore(S.profiles, d, without_missing=p != "/api/restore")
        if p == "/api/profile": return S.profiles.save(d)
        if p == "/api/profile/remove": return S.profiles.remove(d["id"])
        if p == "/api/contribute/plan": return S.contributions.plan(d["item"])
        if p == "/api/contribute/check": return S.contributions.check(d, unpack(d.get("images")))
        if p == "/api/contribute": return S.contributions.submit(d, unpack(d.get("images")))
        if p == "/api/contribution": return S.contributions.open(d["id"])
        if p == "/api/contribution/review": return S.contributions.review(d)
        if p == "/api/contribution/withdraw": return S.contributions.withdraw(d)
        raise ValueError("Unknown request")

    def log_message(self, *a): pass


class Server(ThreadingHTTPServer):
    """On Windows the usual setting would let a second copy share the address, and each would then write to the same collection."""
    allow_reuse_address = os.name != "nt"
    request_queue_size = 128          # a collection page asks for all its photos at once. With the usual 5 in line, Windows turned some away and their pictures stayed empty


if __name__ == "__main__":
    # The address comes first. A second copy stops here, before it touches the collection the first one has open.
    try: server = Server(("127.0.0.1", PORT), H)
    except OSError as e: sys.exit(f"Oddbinder is already running, or another program uses http://127.0.0.1:{PORT}. Nothing was opened. ({e})")
    print("Loading reference cards..."); S = Service()
    print(f"Ready: http://127.0.0.1:{PORT}  (Ctrl+C to stop)")
    if "--no-browser" not in sys.argv: threading.Timer(.5, webbrowser.open, [f"http://127.0.0.1:{PORT}"]).start()
    server.serve_forever()
