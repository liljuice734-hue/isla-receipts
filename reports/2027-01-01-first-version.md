# Isla Receipts: first version

1 January 2027. On this PC only. Not yet saved in git; waits for review.

## Checked

- 56 tests passed. One of them uses the real reader, the others use its saved readings
- All seven sample photos were read by the real reader: 3 to 5 seconds each, and about 12 for the first
- The demo was used in Edge: doubts, a word taken from the photo, a wrong file, deleting, sums, the Excel file, and phone width

## Found and fixed

- A faded receipt was read as nonsense. It now gets a second try with more contrast, which finds the right total and day
- Loading several photos at once could break the database connection. This came up in the browser, not in the first tests. A test for it was added
- On 1 January the sums page started on that day and showed nothing. It now starts with the last 12 months

## Not checked

- Real receipts and real phone photos. **This is the most important next check**
- Excel itself. The file was opened with a Python library
