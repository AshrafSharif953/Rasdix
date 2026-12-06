# Checking the numbers yourself

You do not have to take our word for the arithmetic. This folder has a tiny sales file and the
numbers Waznoun produces from it, worked out by hand below. Load `sample_sales.csv` in the app and
compare the screen with this page. If they disagree, that is a bug worth reporting.

## The file

`sample_sales.csv`: eight rows, three customers, one cancelled order.

| order | date | customer | product | qty | price | cost | status |
| --- | --- | --- | --- | --- | --- | --- | --- |
| A1 | 2026-01-05 | سلمى | شاي | 2 | 50 | 30 | done |
| A2 | 2026-01-06 | محمود | قهوة | 1 | 100 | 60 | done |
| A3 | 2026-01-20 | سلمى | شاي | 1 | 50 | 30 | done |
| A4 | 2026-02-02 | محمود | قهوة | 3 | 100 | 60 | done |
| A5 | 2026-02-10 | نور | سكر | 2 | 40 | 25 | done |
| A6 | 2026-02-14 | سلمى | شاي | 2 | 50 | 30 | cancelled |
| A7 | 2026-03-01 | محمود | قهوة | 1 | 100 | 60 | done |
| A8 | 2026-03-08 | نور | سكر | 4 | 40 | 25 | done |

## Expected numbers, by hand

Revenue, leaving out the cancelled row A6 (2 x 50 = 100):

100 + 100 + 50 + 300 + 80 + 100 + 160 = **890**

Cost, summed over the same rows: 30 + 60 + 30 + 60 + 25 + 60 + 25 = **290**

Profit = 890 - 290 = **600**. Margin = 600 / 890 x 100 = **67.42%**

Orders = **7** (A6 is cancelled). Average order = 890 / 7 = **127.14**

Customers = **3**. Cancellation rate = 1 cancelled of 8 rows = **12.5%**

Break-even at a fixed cost of 100: 100 / 0.6742 = **148.33**. Earned 890, so the gap is **741.67**.

Customer value, twelve months:

- محمود: 3 orders, 500 revenue, average order 166.67, first order 2026-01-06, file ends 2026-03-08
  (61 days = 2.004 months), 2 intervals, so 0.998 per month, so 166.67 x 0.998 x 12 = **1996.07**
- نور: 2 orders, 240 revenue, average order 120, first order 2026-02-10, 26 days = 0.854 months,
  1 interval, so 1.171 per month, so 120 x 1.171 x 12 = **1685.91**
- سلمى: 2 live orders, 150 revenue, average order 75, first order 2026-01-05, 62 days = 2.037 months,
  1 interval, so 0.491 per month, so 75 x 0.491 x 12 = **441.87**

Retention: the January cohort is سلمى and محمود (2 customers); only محمود bought again in February (order A4; سلمى's only February order, A6, is cancelled), so
month 1 = **0.5**. The February cohort is نور (1 customer); نور bought again in March, so month 1 =
**1.0**. Average of the two cohort rates = **0.75** (unweighted). Pooled over all 3 customers, 2 of 3 bought again = **0.667**. Month 3 is blank: April is not in the file.

## One thing to watch: a `cost` column

The file's cost column is read as **the cost of that row**, not the cost of one unit. That is why the
profit above is 600 and not 350. Be aware: in this very file the cost looks per-unit (30 on both quantity 2 and quantity 1, 60 on both quantity 1 and 3), and under that reading profit would be 350 and margin 39.3%. The numbers above are for the plain reading, which the app takes when eight rows are too few to tell. When the header says "unit cost", "cost per item" or "سعر الشراء",
or when the data itself shows a cost that does not grow with quantity across enough rows, the app
switches to per-unit and multiplies by the quantity. With eight rows it cannot tell, so it takes the
plain reading and shows it.

If your file carries a per-unit cost under a plain `cost` header, rename the column to `unit cost`
before importing, and the totals will match your own arithmetic.

## Reporting a difference

Open an issue with the row you think is wrong, the number you expected, and how you worked it out.
Please use this made-up file or your own anonymised one, never a real company file.

## The same numbers in the PDF and the workbook

The screen, the PDF and the Excel file all read the same figure once, so they cannot drift apart
without a test failing. `tests/test_report_matches_dashboard.py` builds both files from the app's own
sample file, reads the numbers back out of the finished PDF and the finished workbook, and compares
them with the figures the dashboard shows: revenue, profit, orders, average order, margin, customers,
cancellation rate, and the monthly sheet's total against the yearly total. It also checks that the
Arabic workbook opens right-to-left and the English one does not.

That test runs on every build, before the installer is made. If you ever see a report that disagrees
with the screen, the build that produced it should not have passed.
