"""Saving small files so that a crash, a full disk or a syncing folder can't leave one half written."""
from __future__ import annotations
import json, os, time
from pathlib import Path


def write(f: Path, text: str, keep=False):
    """Writes beside the file first and then swaps it in. keep leaves the version before it as <name>.bak."""
    f.parent.mkdir(parents=True, exist_ok=True); tmp = f.with_suffix(".tmp")
    with open(tmp, "w", encoding="utf-8") as o: o.write(text); o.flush(); os.fsync(o.fileno())
    if keep and f.exists() and _reads(f): _swap(f, f.with_suffix(".bak"))
    _swap(tmp, f)


def _reads(f):
    try: json.loads(f.read_text(encoding="utf-8")); return True
    except ValueError: return False


def _swap(a: Path, b: Path):
    """OneDrive and virus scanners hold a file open for a moment, and Windows then refuses to replace it."""
    for wait in (.05, .1, .2, .4, .8, None):
        try: return a.replace(b)
        except PermissionError:
            if wait is None: raise OSError("That file is in use by another program, so nothing was saved. Try again in a moment.") from None
            time.sleep(wait)


def read(f: Path):
    """The file, or the version before it when the file is damaged or missing."""
    try: return json.loads(f.read_text(encoding="utf-8"))
    except (ValueError, FileNotFoundError):
        try: return json.loads(f.with_suffix(".bak").read_text(encoding="utf-8"))
        except (ValueError, FileNotFoundError): raise ValueError(f"The file {f.name} is damaged and there is no earlier copy. It was left where it is, in {f.parent}.") from None
