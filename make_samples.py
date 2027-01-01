"""Draws invented receipts and "photographs" them: crooked, in poor light, faded or cut off. The right answers go to samples/answers.json."""
import json, random
from pathlib import Path
from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

F = "C:/Windows/Fonts/"; W = 620


def paper(rows, font="consola.ttf", size=25, pad=34):
    """rows: text, (left, right), or a tuple with a style: big, center, line."""
    fonts = {k: ImageFont.truetype(F + font, s) for k, s in (("n", size), ("b", int(size * 1.45)))}; im = Image.new("L", (W, 2600), 252); d = ImageDraw.Draw(im); y = pad
    for r in rows:
        if r == "-": d.text((pad, y), "-" * int((W - 2 * pad) / d.textlength("-", fonts["n"])), 40, fonts["n"]); y += size * 1.3; continue
        if isinstance(r, str): r = ("c", r)
        if r[0] in ("c", "b"): f = fonts["b" if r[0] == "b" else "n"]; d.text(((W - d.textlength(r[1], f)) / 2, y), r[1], 30, f); y += f.size * 1.35
        elif r[0] == "l": d.text((pad, y), r[1], 30, fonts["n"]); y += size * 1.35
        else: a, b = r[-2:]; f = fonts["b" if r[0] == "B" else "n"]; d.text((pad, y), a, 30, f); d.text((W - pad - d.textlength(b, f), y), b, 30, f); y += f.size * 1.35
    return im.crop((0, 0, W, int(y + pad)))


def photo(im, angle=0, lean=0, blur=0.6, dark=1.0, fade=0, shadow=False, noise=6, seed=1, cut=0, table=(96, 74, 58)):
    r = random.Random(seed)
    if fade: im = im.point(lambda v: int(252 - (252 - v) * (1 - fade)))
    w, h = im.size; big = Image.new("RGB", (w + 240, h + 240), table); mask = Image.new("L", big.size, 0); big.paste(Image.merge("RGB", (im, im.point(lambda v: int(v * .985)), im.point(lambda v: int(v * .94)))), (120, 120)); mask.paste(255, (120, 120, 120 + w, 120 + h)); W2, H2 = big.size
    if lean: k = lean * w; big = big.transform(big.size, Image.Transform.QUAD, (-k, 0, 0, H2, W2, H2, W2 + k, 0), Image.Resampling.BICUBIC, fillcolor=table)
    big = big.rotate(angle, Image.Resampling.BICUBIC, expand=True, fillcolor=table)
    if shadow: s = Image.linear_gradient("L").rotate(70, expand=False).resize(big.size).point(lambda v: 110 + int(v * .57)); big = ImageChops.multiply(big, Image.merge("RGB", (s, s, s)))
    big = big.filter(ImageFilter.GaussianBlur(blur)).point(lambda v: int(v * dark)); g = Image.effect_noise(big.size, noise * 4).convert("L"); big = ImageChops.add(big, Image.merge("RGB", (g, g, g)), scale=1, offset=-128)
    return big.crop((0, 0, big.width, int(big.height * (1 - cut)))) if cut else big


def main(out=Path("samples")):
    out.mkdir(exist_ok=True); A = {}
    def put(name, im, **a): im.save(out / f"{name}.jpg", quality=82); A[name] = a
    put("1-groceries", photo(paper([("b", "CHOMA FRESH MARKET"), "Plot 14, Livingstone Road, Choma", "TPIN: 1000000011", "Tel: 0970 000 011", "-", ("l", "Date: 18/12/2026  Time: 14:32"), ("l", "Receipt No: 004512"), ("l", "Cashier: Ruth"), "-", ("r", "MAIZE MEAL 25KG", "245.00"), ("r", "COOKING OIL 2L", "98.00"), ("r", "SUGAR 2KG x2", "124.00"), ("r", "BREAD x3", "72.00"), "-", ("r", "SUBTOTAL", "464.66"), ("r", "VAT 16%", "74.34"), ("B", "TOTAL", "K539.00"), ("r", "CASH", "600.00"), ("r", "CHANGE", "61.00"), "-", "Thank you. Come again"]), 2.5), shop="CHOMA FRESH MARKET", tpin="1000000011", day="2026-12-18", number="004512", total=53900, vat=7434, paid="Cash")
    put("2-fuel", photo(paper([("b", "MOSI FUEL"), "Great East Road, Lusaka", "TPIN 1000000022", "-", ("l", "2026-12-19 07:05"), ("l", "Invoice: F-88213"), ("l", "Pump 4"), ("l", "Petrol"), ("r", "Litres", "28.40"), ("r", "Price per litre", "K32.50"), "-", ("B", "Total", "K923.00"), ("r", "Visa", "923.00"), "VAT included"], "arial.ttf", 26), -4, .05, .8, .8, shadow=True, seed=2, table=(60, 66, 72)), shop="MOSI FUEL", tpin="1000000022", day="2026-12-19", number="F-88213", total=92300, vat=None, paid="Card")
    put("3-hardware", photo(paper([("b", "Kafubu Hardware Ltd"), "Ndola", "TPIN: 1000000033", "TAX INVOICE", "-", ("l", "Invoice No. KH/2026/0931"), ("l", "Date 21 Dec 2026"), "-", ("r", "Cement 50kg   10 @ 185.00", "1,850.00"), ("r", "Nails 1kg   4 @ 65.00", "260.00"), ("r", "Paint white 5L   2 @ 420.00", "840.00"), "-", ("r", "Sub total", "2,950.00"), ("r", "VAT (16%)", "472.00"), ("B", "Amount due", "3,422.00"), ("r", "Mobile money", "3,422.00")], "calibri.ttf", 28), 1, .03, .7, .95, seed=3, table=(140, 120, 90)), shop="Kafubu Hardware Ltd", tpin="1000000033", day="2026-12-21", number="KH/2026/0931", total=342200, vat=47200, paid="Mobile money")
    put("4-faded", photo(paper([("b", "RIVERSIDE CAFE"), "Livingstone", "-", ("l", "22/12/26 12:48   Bill 771"), ("l", "Table 6"), "-", ("r", "2 Nshima with fish", "170.00"), ("r", "1 Coffee", "35.00"), ("r", "2 Mineral water", "24.00"), "-", ("B", "TOTAL", "229.00"), ("r", "Paid cash", "230.00"), ("r", "Change", "1.00")]), 3, 0, 1.1, .92, fade=.62, seed=4, noise=8), shop="RIVERSIDE CAFE", tpin=None, day="2026-12-22", number="771", total=22900, vat=None, paid="Cash")
    put("5-cut-off", photo(paper([("b", "STATION STATIONERS"), "Cairo Road, Lusaka", "TPIN: 1000000055", "-", ("l", "Date: 23/12/2026"), ("l", "Receipt: 90117"), "-", ("r", "A4 paper 5 reams", "450.00"), ("r", "Blue pens box", "85.00"), ("r", "Stapler", "120.00"), "-", ("B", "TOTAL", "655.00"), ("r", "CASH", "700.00")]), -2, 0, .6, 1, seed=5, cut=.33), shop="STATION STATIONERS", tpin="1000000055", day="2026-12-23", number="90117", total=None, vat=None, paid=None)
    put("6-wrong-sum", photo(paper([("b", "LUKASHYA SPARES"), "Kasama", "TPIN: 1000000066", "-", ("l", "Date: 03/12/2026"), ("l", "Receipt No: 3320"), "-", ("r", "Brake pads", "380.00"), ("r", "Oil filter", "95.00"), ("r", "Engine oil 4L", "420.00"), "-", ("B", "TOTAL", "K985.00"), ("r", "AIRTEL MONEY", "985.00")], "cour.ttf", 26), .5, 0, .5, 1, seed=6), shop="LUKASHYA SPARES", tpin="1000000066", day="2026-12-03", number="3320", total=98500, vat=None, paid="Mobile money")
    put("7-same-again", photo(paper([("b", "CHOMA FRESH MARKET"), "Plot 14, Livingstone Road, Choma", "TPIN: 1000000011", "Tel: 0970 000 011", "-", ("l", "Date: 18/12/2026  Time: 14:32"), ("l", "Receipt No: 004512"), ("l", "Cashier: Ruth"), "-", ("r", "MAIZE MEAL 25KG", "245.00"), ("r", "COOKING OIL 2L", "98.00"), ("r", "SUGAR 2KG x2", "124.00"), ("r", "BREAD x3", "72.00"), "-", ("r", "SUBTOTAL", "464.66"), ("r", "VAT 16%", "74.34"), ("B", "TOTAL", "K539.00"), ("r", "CASH", "600.00"), ("r", "CHANGE", "61.00"), "-", "Thank you. Come again"]), -6, .04, .9, .75, shadow=True, seed=7, table=(40, 50, 44)), shop="CHOMA FRESH MARKET", tpin="1000000011", day="2026-12-18", number="004512", total=53900, vat=7434, paid="Cash")
    (out / "answers.json").write_text(json.dumps(A, indent=1), "utf-8")


if __name__ == "__main__": main()
