"""The book of receipts. A receipt counts only after a person has checked it."""
import hashlib, io, json, re, sqlite3, threading
from datetime import date, datetime
from pathlib import Path
from .find import CATEGORIES, FIELDS, NEED, PAID, category, find

class Stop(Exception):
    def __init__(self, status: int, text: str): super().__init__(text); self.status = status


class Answer(list):
    """All rows at once, so that nothing is read outside the lock."""
    def __init__(self, rows, last): super().__init__(rows); self.lastrowid = last
    def fetchone(self): return self[0] if self else None


class Database:
    """One connection for all requests. Only one of them may use it at a time."""
    def __init__(self, file: Path, lock): self.lock = lock; self.c = sqlite3.connect(file, check_same_thread=False, isolation_level=None); self.c.row_factory = sqlite3.Row
    def execute(self, sql: str, values=()) -> Answer:
        with self.lock: x = self.c.execute(sql, values); return Answer(x.fetchall(), x.lastrowid)
    def close(self):
        with self.lock: self.c.close()


def name(t: str) -> str: return re.sub(r"[^a-z0-9]", "", (t or "").lower())


class Book:
    def __init__(self, folder: Path, now=datetime.now):
        self.photos, self.now, self.lock = folder / "photos", now, threading.RLock(); self.photos.mkdir(parents=True, exist_ok=True); self.db = Database(folder / "receipts.db", self.lock)
        self.db.c.executescript("""PRAGMA journal_mode = WAL;
            CREATE TABLE IF NOT EXISTS receipts (id INTEGER PRIMARY KEY, mark TEXT NOT NULL UNIQUE, file TEXT NOT NULL, width INTEGER, height INTEGER, added TEXT NOT NULL, pieces TEXT NOT NULL, found TEXT NOT NULL,
              shop TEXT, tpin TEXT, day TEXT, number TEXT, total INTEGER, vat INTEGER, paid TEXT, category TEXT, note TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'new', checked TEXT, changed TEXT NOT NULL DEFAULT '[]', confirmed TEXT NOT NULL DEFAULT '[]');""")
    def close(self): self.db.close()
    def add(self, file: str, photo: bytes, size, pieces) -> dict:
        mark = hashlib.sha256(photo).hexdigest()
        with self.lock:
            if x := self.db.execute("SELECT id, state FROM receipts WHERE mark = ?", (mark,)).fetchone(): raise Stop(409, "This same photo is there already")
            f = find(pieces, self.now().date()); v = {k: f[k]["value"] for k in FIELDS}; known = next((r["category"] for r in self.db.execute("SELECT shop, category FROM receipts WHERE state = 'checked' ORDER BY checked DESC") if name(r["shop"]) == name(v["shop"])), None) if v["shop"] else None
            (self.photos / f"{mark}.jpg").write_bytes(photo); i = self.db.execute("INSERT INTO receipts (mark, file, width, height, added, pieces, found, shop, tpin, day, number, total, vat, paid, category) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)", (mark, file[:120], *size, self.now().isoformat(timespec="seconds"), json.dumps(pieces), json.dumps(f), *v.values(), known or category(pieces))).lastrowid
        return self.one(i)
    def row(self, i: int): return self.db.execute("SELECT * FROM receipts WHERE id = ? AND state <> 'gone'", (i,)).fetchone() or (_ for _ in ()).throw(Stop(404, "There is no such receipt"))
    def photo(self, i: int) -> Path: return self.photos / f"{self.row(i)['mark']}.jpg"
    def twin(self, r) -> str:
        """Another receipt that looks like the same purchase."""
        for x in self.db.execute("SELECT * FROM receipts WHERE id <> ? AND state <> 'gone' AND total = ?", (r["id"], r["total"])):
            same = name(x["shop"]) == name(r["shop"]) or (x["tpin"] and x["tpin"] == r["tpin"])
            if same and ((x["number"] and name(x["number"]) == name(r["number"])) or (x["day"] == r["day"] and not (x["number"] and r["number"]))): return f"It looks like number {x['id']} in this list, {x['file']}"
        return ""
    def doubts(self, r) -> dict:
        """What a person must still look at. A value that was changed by a person has no doubt from the reader."""
        f, changed, ok = json.loads(r["found"]), json.loads(r["changed"]), json.loads(r["confirmed"]); d = {k: f[k]["doubt"] for k in FIELDS if f[k]["doubt"] and k not in changed}
        for k in NEED:
            if r[k] in (None, ""): d[k] = "This is needed"
        if r["day"] and r["day"] > self.now().date().isoformat(): d["day"] = "This day is in the future"
        if t := self.twin(r): d["twin"] = t
        if not r["category"]: d["category"] = "Choose what it was for"
        return {k: v for k, v in d.items() if k not in ok or (k in NEED and r[k] in (None, "")) or k == "category"}
    def one(self, i: int) -> dict:
        r = self.row(i); f = json.loads(r["found"]); return {**{k: r[k] for k in ("id", "file", "width", "height", "state", "category", "note", *FIELDS)}, "pieces": json.loads(r["pieces"]), "boxes": {k: f[k]["box"] for k in FIELDS if f[k]["box"]}, "doubts": self.doubts(r), "changed": json.loads(r["changed"])}
    def all(self) -> list[dict]:
        out = []
        for r in self.db.execute("SELECT * FROM receipts WHERE state <> 'gone' ORDER BY state = 'checked', id"): out.append({k: r[k] for k in ("id", "file", "shop", "day", "total", "category", "state")} | {"doubts": len(self.doubts(r)) if r["state"] == "new" else 0})
        return out
    def edit(self, i: int, values: dict, confirmed: list[str]) -> dict:
        """Takes what the person wrote. Every check is done again."""
        with self.lock:
            r = self.row(i)
            if r["state"] == "checked": raise Stop(409, "This is finished. Open it again first")
            f = json.loads(r["found"]); changed = [k for k in FIELDS if values[k] != f[k]["value"]]; before = {k: r[k] for k in FIELDS}
            # A confirmation counts for the value that the person saw, not for a later one.
            ok = [k for k in dict.fromkeys(confirmed) if k in (*FIELDS, "twin") and (k == "twin" and values["total"] == before["total"] and values["number"] == before["number"] or k != "twin" and values[k] == before[k])]
            self.db.execute(f"UPDATE receipts SET {', '.join(f'{k} = ?' for k in FIELDS)}, category = ?, note = ?, changed = ?, confirmed = ? WHERE id = ?", (*(values[k] for k in FIELDS), values["category"], values["note"], json.dumps(changed), json.dumps(ok), i))
        return self.one(i)
    def finish(self, i: int) -> dict:
        with self.lock:
            r = self.row(i)
            if d := self.doubts(r): raise Stop(409, f"Still to check: {len(d)}")
            self.db.execute("UPDATE receipts SET state = 'checked', checked = ? WHERE id = ?", (self.now().isoformat(timespec="seconds"), i))
        return self.one(i)
    def reopen(self, i: int) -> dict: self.row(i); self.db.execute("UPDATE receipts SET state = 'new', checked = NULL WHERE id = ?", (i,)); return self.one(i)
    def remove(self, i: int) -> None:
        with self.lock: r = self.row(i); (self.photos / f"{r['mark']}.jpg").unlink(missing_ok=True); self.db.execute("DELETE FROM receipts WHERE id = ?", (i,))
    def sums(self, a: str, b: str) -> dict:
        rows = [dict(r) for r in self.db.execute("SELECT * FROM receipts WHERE state = 'checked' AND day BETWEEN ? AND ? ORDER BY day, id", (a, b))]; by = {c: sum(r["total"] for r in rows if r["category"] == c) for c in CATEGORIES}
        return {"from": a, "to": b, "count": len(rows), "total": sum(r["total"] for r in rows), "vat": sum(r["vat"] or 0 for r in rows), "categories": [{"name": c, "total": n} for c, n in by.items() if n], "open": self.db.execute("SELECT COUNT(*) FROM receipts WHERE state = 'new'").fetchone()[0], "rows": rows}
    def excel(self, a: str, b: str) -> bytes:
        from openpyxl import Workbook
        from openpyxl.styles import Font
        from openpyxl.utils import get_column_letter
        s = self.sums(a, b); w = Workbook(); sh = w.active; sh.title = "Receipts"; heads = ["Number", "Day", "Shop", "TPIN", "Receipt", "For", "Paid by", "Total", "VAT", "Note", "Changed by a person", "Photo"]; sh.append(heads)
        for r in s["rows"]: sh.append([r["id"], date.fromisoformat(r["day"]), r["shop"], r["tpin"], r["number"], r["category"], r["paid"], r["total"] / 100, (r["vat"] / 100) if r["vat"] is not None else None, r["note"], ", ".join(json.loads(r["changed"])), r["file"]])
        for row in sh.iter_rows(min_row=2):
            for c in row:
                if isinstance(c.value, str): c.data_type = "s"  # text is never a formula
                if c.column in (8, 9): c.number_format = "#,##0.00"
                if c.column == 2: c.number_format = "d mmm yyyy"
        n = len(s["rows"]) + 1; t = w.create_sheet("Sums"); t.append(["For", "Total"])
        for c in s["categories"]: t.append([c["name"], f"=SUMIF(Receipts!F2:F{n},A{t.max_row + 1},Receipts!H2:H{n})"])
        if s["categories"]: t.append(["All", f"=SUM(B2:B{t.max_row})"])
        for sheet, widths in ((sh, (9, 13, 30, 14, 16, 22, 15, 12, 11, 30, 22, 24)), (t, (26, 14))):
            sheet.freeze_panes = "A2"
            for c in sheet[1]: c.font = Font(bold=True)
            for i, x in enumerate(widths, 1): sheet.column_dimensions[get_column_letter(i)].width = x
        for c in t["B"][1:]: c.number_format = "#,##0.00"
        out = io.BytesIO(); w.save(out); return out.getvalue()
