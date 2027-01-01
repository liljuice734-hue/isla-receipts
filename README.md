# Isla Receipts

Take a photo of a receipt. This program reads the shop, day, total, VAT and more, and shows what it isn't sure about. A person checks it beside the photo. Then everything goes into one list and an Excel file.

This is a demo project by IslaTech. The seven receipts are invented.

## What it does

- Reads the photo **on your computer**, with a small neural network (RapidOCR). Nothing is sent to anyone, and no account is needed
- Finds the values by fixed rules, and shows where in the photo each one stands
- Doubts itself: faint writing, lines that don't add up to the total, a payment that differs, a day such as 03/12 that can be read in two ways, or a purchase that is there already
- Counts a receipt only after a person has cleared every doubt
- Learns what each shop is for, from your own choices
- Gives the sums for a time, and an Excel file

## Try it

Needs Python 3.12 and about 400 MB of space.

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python demo.py
```

Reading the seven receipts takes about a minute. Then open http://127.0.0.1:8270.

To start with your own receipts:

```powershell
.venv\Scripts\python -m app.main
```

The photos and the list are kept in the `receipts` folder. Make copies of it.

## Good to know

- It reads printed receipts in English. Handwriting is not read well.
- On the seven samples it found every total that can be seen, and no wrong value without a warning. Seven drawn receipts are a small test. Real ones will be harder.
- It can still miss a mistake. Compare each total with the photo.
- It doesn't check a receipt with ZRA, and it is not tax advice. Keep the paper as long as the law asks.
- It is for one person on one computer. It has no sign-in, so don't open it to a network.
- The place and phone model that a phone writes into a photo are removed.
- Deleting a receipt deletes its photo for good.

## Tests

```powershell
.venv\Scripts\python -m pip install -r requirements-dev.txt
.venv\Scripts\python -m pytest
```

`make_samples.py` draws the sample receipts, and `save_read.py` saves what the reader sees for the tests.
