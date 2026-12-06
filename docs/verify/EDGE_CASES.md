# The hard cases

The other file in this folder is the easy case: eight clean rows. This one is the file a real shop
actually sends. Eleven rows, and seven things wrong with them. Load it, and compare the screen with
the numbers below. Every number here was worked out by hand first, then checked against the app.

Files: `edge_cases.csv` and `edge_cases.xlsx`. Both give the same numbers, which is itself a check.

| order | date | customer | product | qty | price | cost | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| E1 | 2026-01-05 | سلمى | شاي | 2 | 50 | 30 | done |
| E2 | 2026-01-06 | محمود | قهوة | 1 | 100 | 60 | done |
| E3 | 07/01/2026 | نور | سكر | 2 | 40 | 25 | done |
| E4 | 2026-01-08 | سلمى | شاي | 1 | 50 | 30 | cancelled |
| E5 | 2026-01-09 | محمود | قهوة | 1 | 100 | 60 | returned |
| E6 | 2026-01-10 | نور | سكر | 1 | 40 | 25 | done |
| E6 | 2026-01-10 | نور | سكر | 1 | 40 | 25 | done |
| E7 | 2026-01-12 | سلمى | شاي | 3 | 50 | (empty) | done |
| E8 | ٢٠٢٦-٠١-١٥ | محمود | قهوة | 1 | 100 | 60 | done |
| E9 | 2026-01-16 | نور | سكر | 1 | 40 | 25 | done |
| E10 | 2026-01-18 | محمود | قهوة | -1 | 100 | 60 | done |

## The headline numbers, by hand

Revenue, with the cancelled E4 left out:

100 + 100 + 80 − 100 + 40 + 40 + 150 + 100 + 40 − 100 = **450**

Profit, on the rows that carry a cost (E7 has none, so it is out of profit but stays in revenue):

70 + 40 + 55 − 40 + 15 + 15 + 40 + 15 − 160 = **50**

Margin = 50 / 450 × 100 = **11.11%** (low on purpose: the missing cost on E7 and the two negatives)

Orders = **9** distinct numbers (E6 appears twice but is one order; E4 is cancelled)

Average order = 450 / 9 = **50.00**. Customers = **3**. Cancellation rate = 1 of 10 distinct orders = **10%**

## What each case proves

**Mixed date formats.** `2026-01-05` and `07/01/2026` in the same column. The app reads the second as
7 January 2026, not 1 July, because the other rows in the column settle the order. E3 is therefore
7 January and its revenue is in January.

**Arabic-Indic digits.** `٢٠٢٦-٠١-١٥` is read as 15 January 2026, and it lands in the same January
bucket as the rest. If it had failed to parse, revenue would be 100 lower and the month would look
different.

**A cancelled order.** E4 keeps its row, leaves revenue and profit, and counts once in the
cancellation rate. Revenue without this rule would be 500.

**A return, not a cancellation.** E5 says `returned`. Its quantity and revenue go negative and it
counts against the month, which is the right way round: the money came back. The app reports returns
separately from cancellations, and flags the row in cleaning as "return written with a positive
amount" because that is how the file wrote it.

**A duplicate row.** E6 appears twice with the same order number. Revenue counts it **twice** (80 in
total), while orders counts it once. That is deliberate: without an order number to trust, throwing a
row away would be worse than counting it. Cleaning flags it as one duplicate row, and until it is
fixed the revenue is 40 too high. **This is the one number in this file you should not trust before
cleaning it.**

**A missing cost.** E7 has no cost. Its revenue counts; its profit does not, and the margin is
therefore worked out on the rows that do carry a cost, with the page saying what share of sales that
is. A missing cost is never treated as zero cost, which would have invented 150 of profit.

**A negative quantity that is not a return.** E10 has quantity −1 with status `done`. The app takes
the number at face value: revenue −100, and because the cost was not reversed, profit −160. That is a
different treatment from the `returned` row above, and on purpose: a negative line with no status
saying "return" is a correction the file made, not a return the customer made. If your system writes
returns as negative rows with no status, mark them `returned` so the cost reverses too.

## What cleaning says about this file

Four findings, on the preview page, before anything is applied: one missing value in cost, one in
profit, one duplicate row, and one return written with a positive amount. Nothing is changed until
the owner approves it, and the file on disk is never modified.

## If your numbers disagree with these

Open an issue with the row, the number you expected, and the arithmetic. Use this file or an
anonymised one of your own, never a real company file.
