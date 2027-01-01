"""Saves what the reader sees in the samples, so that most tests need no reader."""
import json
from pathlib import Path
from app.read import Reader, tidy
R = Reader(); out = {}
for f in sorted(Path("samples").glob("*.jpg")): photo, _ = tidy(f.read_bytes()); out[f.stem] = R(photo)
Path("tests/read.json").write_text(json.dumps(out, ensure_ascii=False), "utf-8", newline="\n")
