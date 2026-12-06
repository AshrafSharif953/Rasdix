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

`scripts/bench_large.py` builds a file at the app's own size limit and times the heavy steps. On a
single-core x86_64 Linux VM, with 450,000 rows (25.1 MB, the limit):

| Step | Time |
| --- | --- |
| read and parse the file | 4.2 s |
| map the columns and standardise | 3.0 s |
| find every data issue | 0.8 s |
| auto-clean | 1.0 s |
| headline KPIs | 0.1 s |
| revenue forecast | 0.1 s |
| forecast per product (top 8) | 0.1 s |
| customer value | 0.2 s |
| retention cohorts | 0.6 s |

A Windows laptop is usually faster than that VM; a slow office machine may be slower. The numbers
are a measurement of one machine, not a promise.

## What the app does not know

It does not know your costs unless they are in the file or typed in. It does not know about returns,
stock value, or money not yet collected. It reads what the file says, shows where the file is thin,
and never fills a gap with an assumption.
