# How each number is worked out

Every figure comes from your own file with the arithmetic below. Where a number cannot be honest,
the app leaves it blank instead of guessing, and says why. The same text is inside the app, on the
page "How the numbers work".

| Number | Arithmetic | Code |
| --- | --- | --- |
| Revenue | sum of revenue, cancelled orders left out | `metrics.kpis` |
| Profit and margin | sum of profit on the same rows; margin = profit / revenue × 100 on the rows that carry a cost | `metrics.kpis`, `breakeven.margin_pct` |
| Orders and average order | distinct order numbers; average = revenue / orders | `metrics.kpis` |
| Cancellation rate | cancelled orders / all orders × 100 | `metrics.kpis` |
| Growth | (current − previous) / \|previous\| × 100 | `metrics.growth` |
| Forecast | weighted linear trend + weekday (daily) or month (monthly) seasonality; band = 1.96 × sigma of recent residuals, widening with distance | `forecast.forecast_revenue` |
| Forecast per product | the same method fitted to one product's history | `product_forecast.product_forecasts` |
| Customer value | average order × (orders − 1) / months active × 12 | `clv.clv_table` |
| Retention | buyers again in month k / cohort size; a month the file has not reached shows blank, not zero | `retention.cohort_table` |
| Break-even | fixed costs / (margin / 100) | `breakeven.analyse` |
| Cleaning | each fix listed with the rows it touches, applied to a copy | `cleaning` |

## Checked against hand arithmetic

The expected values in `tests/test_reference_values.py` were worked out on paper, not by running
the code: revenue, profit, average order, margin, cancellation rate, growth, break-even, customer
value, retention, the weekday pattern, and a perfectly flat series the forecast must reproduce.
They run with the rest of the suite on every build.

## Measured performance

`scripts/bench_large.py` builds a file at the app's own size limit and times the whole path, not
just the reading. On a single-core x86_64 Linux VM, with 450,000 rows (25.1 MB, the limit):

| Step | Time |
| --- | --- |
| read and parse the file | 6.6 s |
| map the columns and standardise | 4.0 s |
| find every data issue | 1.0 s |
| auto-clean | 1.5 s |
| headline KPIs | 0.1 s |
| revenue forecast | 0.1 s |
| forecast per product (top 8) | 0.2 s |
| customer value | 0.2 s |
| retention cohorts | 0.7 s |
| **whole path** | **about 15 s** |
| **peak memory** | **542 MB** |

The memory figure is why the file limit is 25 MB: a 542 MB peak fits a 4 GB office laptop with the
browser open, and a file twice that size would not. A machine with less memory than that, or a much
slower disk, will be slower than these numbers, and that has not been measured.

Excel is slower than CSV, and that is the file most shops actually have. Measured the same way, a
`.xlsx` of 100,000 rows (5.1 MB) took **11.2 s** to read and 1.4 s to standardise, so a spreadsheet at
the 25 MB limit is a wait of roughly a minute before the first screen. The app shows a loading state
while it reads; it does not pretend to be instant.

A Windows laptop is usually faster than that VM; a slow office machine may be slower. The numbers
are a measurement of one machine, not a promise.

## What the app does not know

It does not know your costs unless they are in the file or typed in. It does not know about returns,
stock value, or money not yet collected. It reads what the file says, shows where the file is thin,
and never fills a gap with an assumption.
