"""Desktop catalogue thumbnails. These never enter the recognition library."""
import csv
import os
import re
from pathlib import Path
from urllib.parse import urlsplit


class DisplayImages:
    def __init__(self, folder: Path, known):
        self.paths = {}
        self.credits = {}
        index = folder / "index.csv"
        if not index.is_file():
            return
        # One look at the folder. Asking about each of 20,000 files in turn took seconds on Windows.
        with os.scandir(folder) as found:
            files = {e.name for e in found if e.is_file(follow_symlinks=False)}
        with index.open(encoding="utf-8-sig", newline="") as stream:
            for row in csv.DictReader(stream):
                key, name = row.get("entry_id"), row.get("file") or ""
                if key not in known or not re.fullmatch(r"[a-f0-9]{64}\.webp", name):
                    continue
                if name not in files:
                    continue
                source = row.get("source") or ""
                try:
                    url = urlsplit(source)
                    if url.scheme != "https" or not url.hostname:
                        continue
                except ValueError:
                    continue
                self.paths[key] = folder / name
                self.credits[key] = [row.get("credit") or url.hostname, source]
                if row.get("note"):
                    self.credits[key].append(row["note"])

    def raw(self, key):
        return self.paths[key].read_bytes()
