import io, json, threading
from datetime import date, datetime
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from PIL import Image
from app.book import Book, Stop
from app.find import FIELDS, dates, find, lines, text
from app.main import create
from app.read import NotRead, Reader, tidy

HERE = Path(__file__).parents[1]; READ = json.loads((HERE / "tests/read.json").read_text("utf-8")); ANSWERS = json.loads((HERE / "samples/answers.json").read_text("utf-8")); TODAY = date(2027, 1, 1)
def made(*rows, sure=.99):
    """Pieces as the reader gives them, from rows of text."""
    return [{"text": t, "box": [[x, y * 40], [x + len(t) * 12, y * 40], [x + len(t) * 12, y * 40 + 28], [x, y * 40 + 28]], "sure": sure} for y, r in enumerate(rows) for x, t in zip((20, 400), r if isinstance(r, tuple) else (r,))]
def f(*rows, **a): return find(made(*rows, **a), TODAY)

@pytest.mark.parametrize("n", ["1-groceries", "2-fuel", "3-hardware", "5-cut-off", "6-wrong-sum", "7-same-again"])
def test_right_answers(n): r = find(READ[n], TODAY); assert {k: r[k]["value"] for k in ANSWERS[n]} == ANSWERS[n]
def test_clean_receipts_have_no_doubts():
    for n in ("1-groceries", "2-fuel", "3-hardware", "7-same-again"): assert not [k for k, v in find(READ[n], TODAY).items() if v["doubt"]], n
def test_faded_is_marked(): r = find(READ["4-faded"], TODAY); assert r["total"]["value"] == 22900 and r["day"]["value"] == "2026-12-22" and r["total"]["doubt"]
def test_cut_off_has_no_total(): r = find(READ["5-cut-off"], TODAY); assert r["total"]["value"] is None and "No total" in r["total"]["doubt"]
def test_wrong_sum(): assert "K895.00" in find(READ["6-wrong-sum"], TODAY)["total"]["doubt"]
def test_no_wrong_value_without_a_doubt():
    for n, a in ANSWERS.items():
        r = find(READ[n], TODAY)
        for k in ("shop", "day", "total", "vat"): assert r[k]["value"] == a[k] or r[k]["doubt"], (n, k, r[k])

@pytest.mark.parametrize("t, want, doubt", [("18/12/2026", date(2026, 12, 18), ""), ("2026-12-19 07:05", date(2026, 12, 19), ""), ("21 Dec 2026", date(2026, 12, 21), ""), ("22/12/26 12:48", date(2026, 12, 22), ""), ("22/12/2612:48", date(2026, 12, 22), ""), ("03.12.2026", date(2026, 12, 3), "12 Mar"), ("12/25/2026", date(2026, 12, 25), ""), ("05/05/2026", date(2026, 5, 5), "")])
def test_days(t, want, doubt): d = dates(t); assert d[0][0] == want and (doubt in d[0][1] if doubt else not d[0][1])
@pytest.mark.parametrize("t", ["31/02/2026", "0970 000 011", "1000000011", "10.50", "99/99/99"])
def test_not_days(t): assert dates(t) == []
def test_future_and_old_days(): assert "future" in f("SHOP", "01/02/2027")["day"]["doubt"] and "year ago" in f("SHOP", "20/11/2024")["day"]["doubt"]
def test_total_is_not_subtotal(): r = f("BIG SHOP", ("Rice", "100.00"), ("SUB-TOTAL", "100.00"), ("VAT", "16.00"), ("TOTAL", "116.00")); assert r["total"]["value"] == 11600 and not r["total"]["doubt"]
def test_total_items_is_not_money(): assert f("SHOP", ("Rice", "50.00"), ("TOTAL", "50.00"), ("TOTAL ITEMS", "1.00"))["total"]["value"] == 5000
def test_cash_total_does_not_replace_it(): assert f("SHOP", ("Rice", "50.00"), ("TOTAL", "50.00"), ("TOTAL CASH", "100.00"), ("CHANGE", "50.00"))["total"]["value"] == 5000
def test_amount_on_the_next_line(): assert f("SHOP", ("Rice", "50.00"), "TOTAL", "K50.00")["total"]["value"] == 5000
def test_thousands(): assert f("SHOP", ("Cement", "12,450.00"), ("TOTAL", "ZMW 12,450.00"))["total"]["value"] == 1245000
def test_payment_without_total(): r = f("SHOP", ("Rice", "50.00"), ("CASH", "100.00"), ("CHANGE", "50.00")); assert r["total"]["value"] == 5000 and "payment" in r["total"]["doubt"]
def test_unreadable_change(): assert f("SHOP", ("Rice", "50.00"), ("CASH", "100.00"), ("CHANGE", "5?"))["total"]["value"] is None
def test_payment_differs(): assert "payment" in f("SHOP", ("TOTAL", "50.00"), ("CARD", "80.00"))["total"]["doubt"]
def test_unsure_reading_is_marked(): assert "hard to read" in f("SHOP", "18/12/2026", sure=.7)["day"]["doubt"]
def test_short_tpin(): assert "10 digits" in f("SHOP", "TPIN: 100000001")["tpin"]["doubt"]
def test_odd_vat(): assert "16%" in f("SHOP", ("Rice", "100.00"), ("VAT", "40.00"), ("TOTAL", "100.00"))["vat"]["doubt"]
def test_cashier_is_not_cash(): assert f("SHOP", "Cashier: Ruth", ("TOTAL", "5.00"))["paid"]["value"] is None
def test_nothing(): r = find([], TODAY); assert all(v["value"] is None for v in r.values()) and r["shop"]["doubt"] and r["day"]["doubt"]
def test_crooked_lines_stay_together():
    for n in ("1-groceries", "7-same-again"): assert any("TOTAL" in text(r) and "K539.00" in text(r) and len(r) == 2 for r in lines(READ[n])), n


@pytest.fixture
def book(tmp_path): b = Book(tmp_path, now=lambda: datetime(2027, 1, 1, 9)); yield b; b.close()
def add(b, n, photo=None): return b.add(f"{n}.jpg", photo or n.encode(), (900, 1000), READ[n])
def values(r, **a): return {**{k: r[k] for k in (*FIELDS, "category", "note")}, **a}

def test_finish_only_without_doubts(book):
    r = add(book, "6-wrong-sum"); assert set(r["doubts"]) == {"day", "total"}
    with pytest.raises(Stop): book.finish(r["id"])
    r = book.edit(r["id"], values(r), ["day"]); assert set(r["doubts"]) == {"total"}
    r = book.edit(r["id"], values(r, total=89500), ["day"]); assert not r["doubts"] and r["changed"] == ["total"]; assert book.finish(r["id"])["state"] == "checked"
    with pytest.raises(Stop): book.edit(r["id"], values(r, total=1), [])
def test_confirming_counts_for_the_value_that_was_seen(book): r = add(book, "6-wrong-sum"); r = book.edit(r["id"], values(r, total=None), ["total"]); assert "total" in r["doubts"]
def test_empty_needs_are_never_confirmed(book): r = add(book, "5-cut-off"); r = book.edit(r["id"], values(r), ["total"]); assert "total" in r["doubts"]
def test_same_purchase_twice(book):
    add(book, "1-groceries"); r = add(book, "7-same-again"); assert "number 1" in r["doubts"]["twin"]; r = book.edit(r["id"], values(r), ["twin"]); assert not r["doubts"]
    with pytest.raises(Stop) as x: add(book, "1-groceries")
    assert "already" in str(x.value)
def test_category_is_learned(book): r = add(book, "1-groceries"); assert r["category"] == "Goods for sale"; book.edit(r["id"], values(r, category="Food and drinks"), []); book.finish(r["id"]); assert add(book, "7-same-again")["category"] == "Food and drinks"
def test_sums_and_excel(book):
    a, b, c = (add(book, n) for n in ("1-groceries", "2-fuel", "3-hardware")); book.edit(b["id"], values(b, note="=1+1"), [])
    for x in (a, b): book.finish(x["id"])
    s = book.sums("2026-01-01", "2026-12-31"); assert (s["count"], s["total"], s["vat"], s["open"]) == (2, 53900 + 92300, 7434, 1); assert book.sums("2026-12-19", "2026-12-19")["count"] == 1
    w = load_workbook(io.BytesIO(book.excel("2026-01-01", "2026-12-31"))); sh = w["Receipts"]; assert sh["H2"].value == 539 and sh["J3"].value == "=1+1" and sh["J3"].data_type == "s" and w["Sums"]["B2"].value.startswith("=SUMIF")
def test_remove_takes_the_photo_too(book): r = add(book, "2-fuel"); q = book.photo(r["id"]); assert q.exists(); book.remove(r["id"]); assert not q.exists() and book.all() == []

def jpg(size=(600, 800), **a): b = io.BytesIO(); Image.new("RGB", size, "white").save(b, "JPEG", **a); return b.getvalue()
def test_photo_is_turned_and_cleaned():
    x = Image.Exif(); x[0x0112] = 6; x[0x010F] = "SecretPhone"; photo, size = tidy(jpg((800, 600), exif=x)); assert size == (600, 800) and b"SecretPhone" not in photo
@pytest.mark.parametrize("data", [b"", b"hello", jpg()[:300], jpg((50, 50)), b"x" * 12_000_001])
def test_not_photos(data):
    with pytest.raises(NotRead): tidy(data)

@pytest.fixture
def web(tmp_path):
    with TestClient(create(tmp_path, lambda photo: READ["1-groceries"]), headers={"X-Isla": "1"}) as c: yield c
def test_over_the_web(web):
    r = web.post("/api/receipts", content=jpg(), headers={"X-Name": "my%20receipt.jpg"}); assert r.status_code == 201; d = r.json(); assert d["file"] == "my receipt.jpg" and d["total"] == 53900; i = d["id"]
    assert web.post("/api/receipts", content=jpg()).status_code == 409; assert web.post("/api/receipts", content=b"no").status_code == 422; v = {k: d[k] for k in (*FIELDS, "category", "note")}
    for wrong in ({"total": -5}, {"total": "abc"}, {"tpin": "12"}, {"day": "2026-13-01"}, {"paid": "Gold"}, {"category": "x"}, {"more": 1}, {"shop": "a\nb"}): assert web.put(f"/api/receipts/{i}", json={**v, **wrong}).status_code == 422, wrong
    assert web.put(f"/api/receipts/{i}", json=v).status_code == 200; assert web.post(f"/api/receipts/{i}/finish").json()["state"] == "checked"; assert web.get("/api/sums?from=2026-01-01&to=2026-12-31").json()["total"] == 53900; assert web.get("/api/receipts.xlsx/2026-01-01/2026-12-31").content[:2] == b"PK"; assert web.get(f"/api/receipts/{i}/photo").headers["content-type"] == "image/jpeg"; assert web.get("/api/receipts/99").status_code == 404; assert web.post(f"/api/receipts/{i}/reopen").json()["state"] == "new"; assert web.post(f"/api/receipts/{i}/remove").status_code == 200
def test_many_requests_at_once(web):
    from concurrent.futures import ThreadPoolExecutor
    i = web.post("/api/receipts", content=jpg()).json()["id"]; paths = [f"/api/receipts/{i}/photo", "/api/receipts", f"/api/receipts/{i}", "/api/sums?from=2026-01-01&to=2026-12-31"] * 60
    with ThreadPoolExecutor(12) as t: assert {r.status_code for r in t.map(web.get, paths)} == {200}
def test_other_websites_are_kept_out(web): assert web.post("/api/receipts", content=jpg(), headers={"X-Isla": ""}).status_code == 403; assert web.post("/api/receipts", content=jpg(), headers={"Origin": "https://evil.example"}).status_code == 403; assert web.get("/api/receipts", headers={"Host": "evil.example"}).status_code == 403

def test_the_real_reader():
    R = Reader(); photo, _ = tidy((HERE / "samples/2-fuel.jpg").read_bytes()); r = find(R(photo), TODAY); assert r["total"]["value"] == 92300 and r["tpin"]["value"] == "1000000022"; assert R(tidy(jpg())[0]) == []
