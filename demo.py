"""Starts with seven invented receipts, in a new folder. Nothing leaves this computer."""
import os, shutil, sys
from datetime import datetime
from pathlib import Path
import uvicorn
from app.book import Book
from app.main import create
from app.read import Reader, tidy

HERE = Path(__file__).parent; folder = HERE / "demo"; port = int(os.environ.get("PORT", 8270))
if folder.exists(): shutil.rmtree(folder)
reader = Reader(); book = Book(folder, now=lambda: datetime(2027, 1, 1, 9)); files = sorted((HERE / "samples").glob("*.jpg"))
for i, f in enumerate(files, 1): print(f"Reading {i} of {len(files)}: {f.name}", flush=True); photo, size = tidy(f.read_bytes()); book.add(f.name, photo, size, reader(photo))
book.close(); print(f"Open http://127.0.0.1:{port}  Stop with Ctrl+C.", flush=True); uvicorn.run(create(folder, reader), host="127.0.0.1", port=port, log_level="warning")
