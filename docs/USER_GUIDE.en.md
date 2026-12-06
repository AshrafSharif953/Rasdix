# Waznoun user guide

Waznoun turns a sales or accounts file into answers and decisions. It is free, runs on your own computer and sends nothing anywhere.

## 1. Start
1. Open **Data** and upload your file (Excel or CSV). Export it from your accounting, e-commerce or cash system.
2. Check the **Preview** tab: columns found, date range, currency. If the day and month look swapped, switch the date order there.
3. The **Cleaning** tab fixes duplicates and empty rows. Every change is listed and can be undone.

## 2. Read the answers
- **Home** gives you the one-line answer and the three things to act on first.
- **Overview** shows the health score with the reason for every point, and the five items ranked by money at stake. Red means a large share of revenue is at stake, orange medium, blue small.
- **Sales, Products, Customers** are the detail pages. A chart that ends early leaves out the last incomplete period on purpose; the line above it says the date your data reaches.
- **What changed and what is next** explains why revenue moved between two months (volume, price, new products, stopped products add up exactly) and gives a forecast.
- **Follow-through** is where you write a decision, an owner and a due date, then see what happened.
- **Ask your shop** answers questions in plain words from your own numbers.

## 3. Share and repeat
- **Reports** exports a PDF or Excel file.
- **Weekly summary and alerts** run without opening the app:

  `python scripts/weekly_summary.py sales.xlsx --lang en --out reports`

  It writes a text summary, a one-page PDF and, when something is red, an alerts file. The exit code is 2 when there is a red alert, so Windows Task Scheduler or cron can react. To receive it by email set `WAZNOUN_SMTP_HOST`, `WAZNOUN_SMTP_USER`, `WAZNOUN_SMTP_PASSWORD` and `WAZNOUN_MAIL_TO` in your environment; otherwise you only get files.

## 4. Your data
- Everything stays on this machine. Work is saved per user as a file and can be deleted in **Settings**.
- Accounts and roles (admin, analyst, viewer) are in **Settings**. The change log records who uploaded, cleaned, exported or changed roles.
- The AI assistant works without any online service. An online model is optional and only receives summary numbers after you agree.

## 5. Limits you should know
- Waznoun reads what is in the file. It cannot see promotions, stock-outs or competitors.
- One file per project. Several branches or devices need a shared folder (see the README).
