"""The owner's photos on disk: which files may go, and whether a file from outside really is a picture.

A photo stays while anything can still open it: a profile, the version before its last save (<id>.bak), a copy OneDrive made, or a
removed profile. One that nothing names any more waits a day, noted in collection-photos/loose.json, because an open page may still
offer to undo the change. Only files noted there are ever deleted, so a photo this code knows nothing about is left alone.
"""
from __future__ import annotations
import io, json, re, sys, time
from pathlib import Path
from PIL import Image
from . import files

NAME, WAIT, LARGEST = re.compile(r"[0-9a-f]{32}\.jpg"), 86_400, 60_000_000      # seconds a loose photo is kept; pixels in the largest photo accepted


def named(f: Path) -> set[str]:
    """Every photo a profile file names. Read as text, so a file cut short still counts for the part that is left."""
    try: return set(NAME.findall(f.read_bytes().decode("utf-8", "replace")))
    except FileNotFoundError: return set()


class Photos:
    def __init__(self, folder: Path, profiles: Path): self.dir, self.profiles, self.note = folder, profiles, folder / "loose.json"

    def held(self) -> set[str] | None:
        """Every photo some profile file names, or None when one can't be read in full, because then nobody knows what it needs."""
        out = set()
        for f in [*self.profiles.rglob("*.json"), *self.profiles.rglob("*.bak")]:
            try: json.loads(f.read_text(encoding="utf-8"))
            except (OSError, ValueError): return None
            out |= named(f)
        return out

    def _loose(self) -> dict:
        try: d = json.loads(self.note.read_text(encoding="utf-8")); return {n: float(t) for n, t in d.items() if NAME.fullmatch(n)}
        except (OSError, ValueError, TypeError, AttributeError): return {}

    def _save(self, d: dict): files.write(self.note, json.dumps(d))

    def add(self, b: bytes, name: str):
        """Noted as loose before it is written. A crash before its profile is saved then leaves a file that is cleared up later, not one that stays for good."""
        self._save(self._loose() | {name: time.time()}); files.write_bytes(self.dir / name, b)

    def release(self, names: set[str]):
        """Photos a save has just let go of. Anything still named somewhere is kept, and tidy() decides about the rest later."""
        loose = self._loose(); new = {n: time.time() for n in names if n not in loose and (self.dir / n).is_file()}
        if new: self._save(loose | new)

    # The photo an item had before its last replacement can be put back for a day. Taking a photo out on purpose clears this too.
    def _before(self) -> dict:
        try:
            d = json.loads((self.dir / "earlier.json").read_text(encoding="utf-8")); now = time.time()
            return {k: (n, float(t)) for k, (n, t) in d.items() if NAME.fullmatch(n) and now - float(t) < WAIT}
        except (OSError, ValueError, TypeError, AttributeError): return {}

    def earlier(self, pid: str, item: str) -> str | None:
        n = self._before().get(f"{pid} {item}", [None])[0]; return n if n and (self.dir / n).is_file() else None

    def remember(self, pid: str, item: str, name: str | None):
        d = self._before(); k = f"{pid} {item}"
        if not name and k not in d: return
        d.pop(k, None)
        if name: d[k] = (name, time.time())
        try: files.write(self.dir / "earlier.json", json.dumps(d))
        except OSError as e: print("The earlier photo could not be noted, so it can't be put back from the page:", e, file=sys.stderr)       # the save itself went through

    def tidy(self):
        """Deletes noted photos that nothing has named for a day. A problem here must never stop a collection from opening or saving."""
        try:
            for f in self.dir.glob("*.tmp"):                     # half of a write that a crash cut off
                if time.time() - f.stat().st_mtime > WAIT: f.unlink(missing_ok=True)
            loose = self._loose()
            if not loose or (held := self.held()) is None: return
            now = time.time(); left = {}
            for n, since in loose.items():
                if n in held: continue                           # in use again, or for the first time
                if now - since < WAIT: left[n] = since
                else: (self.dir / n).unlink(missing_ok=True)
            if left != loose: self._save(left)
        except OSError as e: print("Unused photos were not cleared up:", e, file=sys.stderr)

    def erase(self, name: str):
        """Its owner took this photo out, so it goes now unless another profile, or another item, still shows it."""
        held = self.held()
        if held is None or name in held: self.release({name}); return
        try: (self.dir / Path(name).name).unlink(missing_ok=True)
        except OSError: self.release({name})                     # held open by another program: tidy() gets it later


# ---- is this a whole picture? web/store.js makes the same check in `whole`. ----
def whole(b: bytes) -> bool:
    """Walks a JPEG from its first marker to its last. A file cut short, or only named .jpg, has no size, no picture data or no end."""
    n, at, size, data = len(b), 2, False, False
    if b[:2] != b"\xff\xd8": return False
    while at + 1 < n:
        if b[at] != 0xFF: return False
        while at < n and b[at] == 0xFF: at += 1
        if at >= n: return False
        m = b[at]; at += 1
        if m == 0xD9: return size and data
        if m == 0x01 or 0xD0 <= m <= 0xD7: continue
        if at + 2 > n: return False
        length = b[at] << 8 | b[at + 1]
        if length < 2 or at + length > n: return False
        if 0xC0 <= m <= 0xCF and m not in (0xC4, 0xC8, 0xCC):
            if length < 8: return False
            h, w = b[at + 3] << 8 | b[at + 4], b[at + 5] << 8 | b[at + 6]; size = 0 < h * w <= LARGEST
            if not size: return False
        at += length
        if m == 0xDA:
            if not size: return False
            data = True; at = _scan(b, at)
    return False


def _scan(b: bytes, at: int) -> int:
    """The end of the picture data: the next marker that isn't a stuffed zero or a restart."""
    while (at := b.find(b"\xff", at)) >= 0 and at + 1 < len(b):
        if b[at + 1] == 0 or 0xD0 <= b[at + 1] <= 0xD7: at += 2
        else: return at
    return len(b)


def opens(b: bytes) -> bool:
    """Whole, and every pixel can be read."""
    if not whole(b): return False
    try:
        with Image.open(io.BytesIO(b), formats=["JPEG"]) as im: im.load()
        return True
    except (OSError, ValueError, SyntaxError, Image.DecompressionBombError): return False
