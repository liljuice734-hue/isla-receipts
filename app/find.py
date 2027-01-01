"""Finds the values of a receipt by fixed rules, and says why a person should look at one."""
import math, re
from datetime import date
from statistics import median

FIELDS = ("shop", "tpin", "day", "number", "total", "vat", "paid"); PAID = ("Cash", "Card", "Mobile money", "Bank", "Other"); NEED = ("shop", "day", "total"); CATEGORIES = ("Goods for sale", "Food and drinks", "Fuel and transport", "Office", "Repairs and tools", "Rent, water and power", "Other")
MONTHS = "jan feb mar apr may jun jul aug sep oct nov dec".split(); AMOUNT = re.compile(r"(?<![\d.,/-])(?:ZMW|K|k)?\s?(\d{1,3}(?:,\d{3})+|\d+)\s?[.,]\s?(\d{2})(?![\d%/-]|[.,]\d)")
TOTAL = re.compile(r"\b(grand\s*total|total\s*due|amount\s*due|amount\s*payable|balance\s*due|total)\b", re.I); NOT_TOTAL = re.compile(r"sub\s*-?\s*total|total\s*(items?|qty|vat|tax|discount|savings)|items?\s*total", re.I); SUB = re.compile(r"sub\s*-?\s*total", re.I); VAT = re.compile(r"\b(v\.?a\.?t|tax)\b", re.I)
HINTS = (("Fuel and transport", r"fuel|petrol|diesel|filling|taxi|bus|transport|parking|toll"), ("Repairs and tools", r"hardware|spares|motor|tyre|garage|cement|paint|tools"), ("Office", r"station[ae]r|paper|print|office|book|computer|toner"), ("Food and drinks", r"caf[eé]|restaurant|grill|nshima|lodge|bakery|lunch|coffee"), ("Rent, water and power", r"zesco|electricity|water|sewerage|rent\b"), ("Goods for sale", r"wholesale|market|supermarket|store|trading"))


def lines(pieces: list[dict]) -> list[list[dict]]:
    """Puts the pieces that stand beside each other into one line, also on a crooked photo."""
    if not pieces: return []
    wide = [(math.dist(p["box"][0], p["box"][1]), math.atan2(p["box"][1][1] - p["box"][0][1], p["box"][1][0] - p["box"][0][0])) for p in pieces]; angle = median(a for w, a in sorted(wide, reverse=True)[:max(3, len(wide) // 2)]); c, s = math.cos(-angle), math.sin(-angle); items = []
    for p in pieces: cx, cy = (sum(q[i] for q in p["box"]) / 4 for i in (0, 1)); items.append((cx * s + cy * c, cx * c - cy * s, math.dist(p["box"][0], p["box"][3]), p))
    items.sort(key=lambda x: x[0]); out = []
    for y, x, h, p in items:
        for row in reversed(out[-4:]):
            near = min(row, key=lambda q: abs(q[1] - x))
            if abs(near[0] - y) < .55 * min(max(h, near[2]), 1.6 * min(h, near[2])) and not any(q[3] is p for q in row): row.append((y, x, h, p)); break
        else: out.append([(y, x, h, p)])
    return [[q[3] for q in sorted(row, key=lambda q: q[1])] for row in sorted(out, key=lambda r: median(q[0] for q in r))]


def text(row) -> str: return "  ".join(p["text"] for p in row)


def amounts(row) -> list[tuple[int, dict]]: return [(int(m[1].replace(",", "")) * 100 + int(m[2]), p) for p in row for m in AMOUNT.finditer(p["text"])]


def dates(t: str) -> list[tuple[date, str]]:
    """All days in a text. With a doubt if the day and the month could be the other way round."""
    out = []
    def add(y, m, d, doubt=""):
        try: out.append((date(y + 2000 if y < 100 else y, m, d), doubt))
        except ValueError: pass
    for m in re.finditer(r"(?<!\d)(20\d\d)[-/.](\d{1,2})[-/.](\d{1,2})(?!\d{3})", t): add(int(m[1]), int(m[2]), int(m[3]))
    for m in re.finditer(r"(?<![\d/.-])(\d{1,2})\s?[-/.]\s?(\d{1,2})\s?[-/.]\s?(20\d\d|\d\d)(?![/.-]?\d{3})", t):
        d, mo, y = int(m[1]), int(m[2]), int(m[3])
        if mo > 12 >= d: d, mo = mo, d; add(y, mo, d)
        else: add(y, mo, d, f"It could also be {mo} {MONTHS[d - 1].title()}" if d <= 12 and d != mo else "")
    for m in re.finditer(r"(?<!\d)(\d{1,2})\s?[- ]?\s?([A-Za-z]{3})[a-z]*\.?,?\s?[- ]?\s?(20\d\d|\d\d)(?!\d)", t):
        if m[2].lower() in MONTHS: add(int(m[3]), MONTHS.index(m[2].lower()) + 1, int(m[1]))
    return [x for x in out if x[0].year >= 2000]


def find(pieces: list[dict], today: date) -> dict:
    """{field: {value, box, doubt}}. Money is whole ngwee."""
    rows = lines(pieces); out = {f: {"value": None, "box": None, "doubt": ""} for f in FIELDS}
    def put(f, value, p, doubt=""): out[f] = {"value": value, "box": p["box"] if p else None, "doubt": doubt or ("This was hard to read" if p and p["sure"] < .88 else "")}
    # The shop: the largest writing near the top.
    top = [r for r in rows[:5] if re.search(r"[A-Za-z]{3}", text(r)) and not re.search(r"tpin|receipt|invoice|date|\btel\b|phone", text(r), re.I)]
    if top: r = max(top, key=lambda r: (max(math.dist(p["box"][0], p["box"][3]) for p in r) - 2 * rows.index(r))); put("shop", re.sub(r"\s+", " ", text(r)).strip(" -*")[:80], r[0])
    for r in rows:
        t = text(r)
        if not out["tpin"]["value"] and (m := re.search(r"T\s?\.?P\s?\.?[I1l]\s?\.?N\b\.?\s?(?:no)?\.?\s?[:#]?\s*([\dOoIl ]{9,14})", t, re.I)):
            n = re.sub(r"[Oo]", "0", re.sub(r"[Il]", "1", m[1])).replace(" ", ""); put("tpin", n, next((p for p in r if m[1].strip()[:4] in p["text"]), r[0]), "" if len(n) == 10 else f"A TPIN has 10 digits, this has {len(n)}")
        if not out["day"]["value"]:
            for p in [*r, {"text": t, "box": r[0]["box"], "sure": min(x["sure"] for x in r)}]:
                if d := dates(p["text"]): put("day", d[0][0].isoformat(), p, "This day is in the future" if d[0][0] > today else "This is more than a year ago" if (today - d[0][0]).days > 366 else d[0][1]); break
        if not out["number"]["value"] and (m := re.search(r"\b(?:receipt|invoice|bill|slip|till slip|ref)\b\s*(?:no|number|num|nr|#)?\.?\s*[:#.]?\s*([A-Z]{0,4}[-/]?\d[\w/-]*)", t, re.I)): put("number", m[1], next((p for p in r if m[1] in p["text"]), r[0]))
    # The total: the last line that says so. If its amount stands alone, it may be one line lower.
    at, sub = None, None
    for i, r in enumerate(rows):
        t = text(r)
        if SUB.search(t) and (a := amounts(r)): sub = a[-1][0]
        elif TOTAL.search(t) and not NOT_TOTAL.search(t):
            a = amounts(r) or (amounts(rows[i + 1]) if i + 1 < len(rows) and not re.search(r"[A-Za-z]{3}", text(rows[i + 1])) else [])
            if a and (at is None or not re.search(r"cash|change|tender", t, re.I)): at = i; put("total", a[-1][0], a[-1][1])
        if VAT.search(t) and not re.search(r"reg|no\b|incl|invoice", t, re.I) and (a := amounts(r)): put("vat", a[-1][0], a[-1][1])
    tendered = change = money = None; lost = False
    for i, r in enumerate(rows):
        t = text(r).lower(); a = amounts(r); kind = "Mobile money" if re.search(r"airtel|mtn|momo|zamtel|mobile\s*money", t) else "Card" if re.search(r"\bvisa\b|master\s*card|\bcard\b|\bpos\b", t) else "Cash" if re.search(r"\bcash\b", t) and "cashier" not in t else None
        if "change" in t: change = a[-1][0] if a else None; lost = not a
        elif kind and (at is None or i >= at or not a): put("paid", kind, r[0]); tendered = a[-1][0] if a else tendered
    total = out["total"]["value"]
    if change is not None and tendered is not None: money = tendered - change
    elif tendered is not None and not lost: money = tendered  # with unreadable change, the payment says nothing about the total
    goods = [a[-1][0] for r in rows[:at if at is not None else 0] if (a := amounts(r)) and not re.search(r"total|\bvat\b|\btax\b|tel|tpin|date", text(r), re.I)]; adds = sum(goods)
    if total is None:
        out["total"]["doubt"] = "No total was found"
        if money: put("total", money, None, "This comes from the payment, not from a total")
    else:
        agree = money == total or (len(goods) == 2 and round(goods[0] * goods[1] / 100) == total); vat = out["vat"]["value"] or 0; show = lambda n: f"K{n / 100:,.2f}"
        if goods and not (len(goods) == 2 and round(goods[0] * goods[1] / 100) == total) and total not in (adds, adds + vat) and adds != sub: out["total"]["doubt"] = f"The lines add up to {show(adds)}"
        elif money is not None and money != total: out["total"]["doubt"] = f"The payment was {show(money)}"
        elif agree or total in (adds, adds + vat): out["total"]["doubt"] = ""  # two places say the same: even faint writing is sure now
        if sub and vat and sub + vat != total: out["vat"]["doubt"] = f"{show(sub)} and {show(vat)} do not make {show(total)}"
        elif vat and not (.13 < vat / max(1, total - vat) < .17): out["vat"]["doubt"] = "This is not 16% of the rest. Some goods may have no VAT"
    for f in NEED:
        if out[f]["value"] is None and not out[f]["doubt"]: out[f]["doubt"] = {"shop": "No name was found", "day": "No day was found"}[f]
    return out


def category(pieces: list[dict]) -> str | None:
    t = " ".join(p["text"] for p in pieces).lower()
    return next((c for c, h in HINTS if re.search(h, t)), None)
