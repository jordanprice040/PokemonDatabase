"""Saving small files so that a crash, a full disk or a syncing folder can't leave one half written."""
from __future__ import annotations
import json, os, sys, time, uuid
from pathlib import Path


def write(f: Path, text: str, keep=False):
    """Writes beside the file first and then swaps it in. keep leaves the version before it as <name>.bak."""
    tmp = _beside(f, text.encode())
    try:
        if keep and f.exists() and _reads(f): swap(f, f.with_suffix(".bak"))
        swap(tmp, f)
    except OSError: tmp.unlink(missing_ok=True); raise


def write_bytes(f: Path, b: bytes):
    """The same for a photo, so a crash can't leave half of one under its real name."""
    tmp = _beside(f, b)
    try: swap(tmp, f)
    except OSError: tmp.unlink(missing_ok=True); raise


def _beside(f: Path, b: bytes) -> Path:
    """A finished copy next to f, under a name no other writer uses."""
    f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_name(f"{f.name}.{uuid.uuid4().hex[:8]}.tmp")
    try:
        with open(tmp, "wb") as o: o.write(b); o.flush(); os.fsync(o.fileno())
    except OSError: tmp.unlink(missing_ok=True); raise
    return tmp


def _reads(f):
    try: json.loads(f.read_text(encoding="utf-8")); return True
    except ValueError: return False


def swap(a: Path, b: Path):
    """OneDrive and virus scanners hold a file open for a moment, and Windows then refuses to replace it."""
    for wait in (.05, .1, .2, .4, .8, None):
        try: return a.replace(b)
        except PermissionError:
            if wait is None: raise OSError("That file is in use by another program, so nothing was saved. Try again in a moment.") from None
            time.sleep(wait)


def gone(f: Path):
    """Deletes a file, waiting the same way for whatever holds it."""
    for wait in (.05, .1, .2, .4, None):
        try: return f.unlink(missing_ok=True)
        except PermissionError:
            if wait is None: raise
            time.sleep(wait)


def read(f: Path):
    """The file, or the version before it when the file is damaged or missing."""
    try: return json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, FileNotFoundError):
        try: return json.loads(f.with_suffix(".bak").read_text(encoding="utf-8"))
        except (ValueError, FileNotFoundError): raise ValueError(f"The file {f.name} is damaged and there is no earlier copy. It was left where it is, in {f.parent}.") from None


# ---- a file with a spare copy ---------------------------------------------------------------
# The spare holds the same as the last save, so nothing is lost when the file itself is damaged. parse turns the text
# into the rows and raises ValueError when the text is not what the app wrote.
def write_twice(f: Path, text: str):
    """Once the file itself is saved, the save counts. A spare that can't be written is only reported, or the same thing would be added again."""
    write(f, text)
    try: write(f.with_suffix(".bak"), text)
    except OSError as e: print(f"{f.name} is saved. Its spare copy could not be updated:", e, file=sys.stderr)


def read_twice(f: Path, parse):
    """The rows in the file, or in its spare when the file is damaged, empty or missing. None when there is neither."""
    found = False
    for x in (f, f.with_suffix(".bak")):
        try:
            if text := x.read_text(encoding="utf-8"): return parse(text)          # a crash can leave a file with nothing in it
        except FileNotFoundError: pass
        except ValueError: found = True
    if found: raise ValueError(f"The file {f.name} is damaged and there is no spare copy that works. It was left where it is, in {f.parent}. Move it out of that folder to start a new one.")
    return None


def spare(f: Path, parse):
    """Gives a file saved by an older version its spare, without waiting for the next change."""
    if not f.exists() or f.with_suffix(".bak").exists(): return
    try:
        if text := f.read_text(encoding="utf-8"): parse(text); write(f.with_suffix(".bak"), text)
    except (ValueError, OSError) as e: print(f"No spare copy of {f.name} could be made:", e, file=sys.stderr)
