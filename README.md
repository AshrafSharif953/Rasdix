# Waznoun

**Business analytics that runs on your own machine. Turn a messy sales export into clear answers, and get a report you can hand to someone.**

Waznoun reads a CSV or Excel sales file (orders, products, quantities, prices, costs, customers, branches, payment methods), finds what is wrong with it, cleans it, analyses it, and produces an Arabic or English PDF/Excel report. No cloud account, no paid API, no tracking and no ads. Two anonymous counters (one per device, one per report) send the app version and nothing else, and both can be switched off. A trial build also runs online in the browser, and says plainly that uploads go to the server and are kept only for the session.

Arabic-first (RTL) with English, French, Spanish and Turkish; dark and light themes; free for internal business use.

`Version 0.69.4` · `499 tests` · `Python 3.10+` · `Licence: Waznoun Free Edition (free to use, closed source)`

**تحليل مبيعات** من ملف Excel أو CSV، تقرير مبيعات جاهز، ويعمل أوفلاين. Sales analysis and Excel sales reports for small business.
Landing page: https://ashrafsharif953.github.io/Waznoun/ · Online trial: https://rasdix-app.onrender.com/

![Home page, Arabic](docs/screenshots/home_ar.png)

---

## What it answers

- What did I sell, and what did I actually earn after cost?
- Which products lose money, and which are quietly fading?
- Which customers come back, which stopped, and who is worth chasing?
- Why did revenue change: more units, different prices, new products, lost products?
- Is this month real growth, or the same customers buying at different prices?
- What looks wrong in the file: duplicates, missing dates, outliers, one product written three ways?
- What is next month likely to look like, and how wrong has that guess been before?
- Did the change I made actually work, on the same customers and the same weekdays?
- What do I tell someone right now? A five-line status you can copy and send.

## Screenshots

| Cleaning studio | Period comparison |
|---|---|
| ![Cleaning](docs/screenshots/cleaning_ar.png) | ![Compare two periods](docs/screenshots/compare_ar.png) |

| Overview | Report (Arabic PDF) |
|---|---|
| ![Overview](docs/screenshots/overview_ar.png) | ![Arabic PDF report](docs/screenshots/report_ar.png) |

A full report you can open before running anything: [sample Arabic PDF report](docs/sample/waznoun-sample-report-ar.pdf) (built from the demo store, fake data).

---

## Features

**Read the file**
- CSV, Excel (multi-sheet), JSON, XML, Parquet, and a local SQLite file.
- A real database, straight from the app: PostgreSQL, MySQL/MariaDB, SQL Server or a SQLite file. Test the connection, pick a table or a view, see the first rows, then say which column is the date, the revenue, the cost, the customer and the product. A query of your own is there as an advanced option, with a row cap and a time limit. Use a login that can only read: the app sends SELECT statements only and refuses anything that would change data (including SQL Server's SELECT ... INTO), but a read-only user is the guarantee that does not depend on the app.
- Optional columns are used where they exist and ignored where they are not: discount, channel, salesperson, branch, supplier, stock.
- Saved import profiles: the mapping you set once for a monthly export is kept under a name, and the app offers it the next time the same file arrives.
- Automatic column detection with a manual mapping fallback for unusual headers. Arabic Windows-1256 files, Arabic-Indic digits, decimal commas and day-first dates are read correctly; when a date could be read two ways the app says so and asks.
- A data-quality check before anything else: row count, missing values per column, duplicates, date coverage, cost coverage.

**Clean it, with the change log to prove it**
- One-click automatic pass: trim spaces, drop exact duplicates, drop rows with no usable date or no revenue, fix stray negatives while keeping real returns negative, and unify name spellings.
- Outliers per column, with a choice for each: keep, cap, replace with the median, or delete.
- One product written two ways is merged automatically (Arabic letter forms, spaces, capital letters).
- Two names that look like the same product, in one language or across two, are suggested with the reason
  (near-identical spelling, or the same price and cost when only those two names share them). A shared price
  on its own is never enough, and nothing is merged until you tick the pair.
- A reconciliation panel before any analysis: rows, revenue, cost and net before and after cleaning, side by
  side, with the rows removed per reason (duplicates, no date, no revenue, negatives corrected), so the
  numbers can be checked before they are trusted.
- Before/after view, a change log in plain words, and the cleaned file as Excel (with a Changes sheet) or CSV. The original file is never modified.

**Understand it**
- Overview with revenue, profit, orders, average order, margin, customers, cancellations, a health score with the reasons, and the five things worth looking at first.
- Sales by period, weekday, category and branch; peak hours and dayparts when the file has an order time.
- Products: margins, loss-makers, thin margins, price jumps, fading sellers.
- Customers: segments, repeat rate, churn risk, top customers.
- Anomalies with a plain explanation of why each one was flagged, including a margin that slips month after month while revenue holds.
- Targets you type once: revenue, profit, margin, orders or average order, with the gap on the overview.
- A budget for each month, next to what actually happened; a month with a budget and no sales stays in the table.
- What the discounts cost: money given away, the margin on discounted sales against sales with no discount, the products where discounts are heaviest, and the rows where a big discount left no profit. The discount never quietly reduces revenue.
- Sales by channel and by salesperson, when the export carries those columns: revenue, profit, margin, orders, average order and share.
- Break-even: type what it costs you to stay open and the app says the revenue you need to cover it, using the margin your own file earned. No cost column, no estimate.
- What a customer is worth over the next twelve months, from how often they actually came back.
- A day where the discount share jumped well above its usual level, flagged like any other unusual event.
- A revenue bridge that adds up: volume, price, new products, lost products, with a check that the parts equal the whole.
- Period comparison over the same customers, the same products and the same weekdays, so an unequal number of Mondays cannot fake a trend.
- Forecast for the next period with a range and the backtest error behind it, and a plain warning when the history is too short.
- Ramadan and the two Eids inside the forecast, worked out offline from the Hijri calendar. They are only
  used when the data holds at least two seasons and a backtest on the last one beats the plain trend; the
  page says which of the two happened and why. Hijri dates can be a day off the announced sighting.
- What-if scenarios, a decision tracker, and receivables with reminder text.
- An assistant that answers questions from your own data and says so when the data cannot answer.

**Report it**
- PDF (Arabic or English) and Excel exports, with customer names maskable.
- The report states what it left out: rows in another currency, and the share of rows that have a cost, because profit without cost is not profit.

**Bring it in on a schedule**
- A saved source can be imported once a week: Waznoun keeps a dated copy of each import, writes a log line
  per import, and never replaces the file you are working on. You get a notice and load the new copy when
  you want it. On Windows the weekly run is a Task Scheduler job (`Waznoun.exe --import-due`).

**Currency**
- One currency at a time, or convert the whole file with rates you type. No rate is ever guessed, and the settings survive a reload.

## Run it

### Windows (offline, the real thing)
Download from [Releases](https://github.com/AshrafSharif953/Waznoun/releases/latest):

- `Waznoun-Setup-<version>.exe` — installer, no admin rights needed.
- `Waznoun-windows-<version>.zip` — portable; unzip and run `Waznoun.exe`.

The exe and the installer are built by CI on Windows Server for every version, and CI checks that every module of the app is inside the exe before the release is published. The build was run on a real Windows desktop on 2026-12-05: the installer went on, the app opened and worked. A newer build is published before anyone has opened it, so each release note says what has and has not been tried. They are not code-signed, so Windows SmartScreen will warn on first run.

### Windows from source
```bat
git clone https://github.com/AshrafSharif953/Waznoun.git
cd Waznoun
setup.bat      :: once: creates .venv and installs requirements
run.bat        :: starts the app
```

### Any OS from source
```bash
git clone https://github.com/AshrafSharif953/Waznoun.git
cd Waznoun
python -m venv .venv && source .venv/bin/activate    # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

### Online (trial)
- Streamlit Community Cloud: https://rasdix.streamlit.app/
- Render: https://rasdix-app.onrender.com/ (free instance, first load can take up to a minute)

The online build is for looking, not for real company data: the file goes to the server and is kept only for the session. It saves nothing and needs no account. See [docs/DEPLOY.md](docs/DEPLOY.md).

## First five minutes

1. Open the app and press **جرّب البيانات التجريبية / Try the demo data**.
2. **Data Cleaning**: run the automatic pass, look at the change table, open the outlier review, download the cleaned Excel.
3. **Overview**: read the health score and the five things to look at first.
4. **Reports**: generate the Arabic PDF and the Excel workbook.
5. **قارن فترتين / Compare two periods**: pick two windows and see what moved, on the same customers and weekdays.

`data/sample_store.csv` is included with problems planted on purpose: a product sold below cost, thin margins, a fading seller, a price jump, a five-day outage, a demand spike and a cancellation wave. `data/sample_messy.csv` exercises the cleaning studio.

## How it performs on big files

Measured on the development machine on 2026-12-06, one run per size, Arabic PDF, all columns kept:

| rows | read the file | prepare the columns | the main numbers | data-quality scan | PDF | Excel | total |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 100,000 | 1.8 s | 3.3 s | 0.04 s | 0.3 s | 1.7 s | 1.7 s | **8.8 s** |
| 400,000 (24 MB, the size of the upload limit) | 7.4 s | 5.5 s | 0.3 s | 1.3 s | 6.8 s | 6.7 s | **28 s** |
| 1,000,000 | read by the database source | 10.9 s | 0.9 s | 3.5 s | 19.4 s | 19.4 s | **54 s** |

An uploaded file is capped at 25 MB, which is around 400,000 rows of this shape; a bigger table is read
through a database source, which is why the million-row line starts after the read. The memory a
million rows takes is about 370 MB.

Two things got faster while measuring: the status column (return / cancelled) used to be read row by
row in Python, and on a million rows that alone took 29 seconds. It is now read in one pass over the
column, 11 seconds at a million rows and 5.5 at 400,000, with the same results on the same data.

These are this machine's numbers, not a promise for every laptop. A slow disk, a slower processor or
the free online tier (about 512 MB of memory) will be slower or fail sooner.

## Known limits

- The Windows build was run on a real Windows desktop on 2026-12-05: the installer went on and the app opened and worked. Still untested: the code signing, the weekly import task through Task Scheduler, and a real SQL Server connection.
- No code signing: SmartScreen warns on first run.
- PostgreSQL 16.2 (50,000 rows) and MariaDB 10.11 (20,000 rows) were run against real local servers: connection, table list, columns, preview, column roles, full read, a manual query, a refused write, a read-only user, the 20-second timeout and the row cap all behaved. SQL Server has not been run against a real server, and it also needs Microsoft's ODBC driver on the machine.
- The online trial cannot reach a database server. It accepts an uploaded SQLite file instead.
- Database connections do not force TLS from inside the app: for a server across the internet, use the server's own TLS setting (PostgreSQL `sslmode`, MySQL `require_secure_transport`) or a tunnel. On a local network this does not come up.
- The online trial runs on a free tier with about 512 MB of memory, so a very large file can fail there while the desktop build handles it.
- An uploaded file is capped at 25 MB (about 400,000 rows). Bigger tables come in through a database source, which reads them a page at a time.
- The database drivers for the source code are in `requirements-extra.txt` (`pyodbc` for SQL Server, plus Microsoft's ODBC Driver 18 on the machine).
- No POS integration and no live sync with a shop system; Waznoun reads a file you export.
- The forecast and the recommendations are statistical estimates, not guarantees.
- The online demos are trials: nothing is stored, and the data goes to the server.
- Clicking a bar opens that product's details on the products page; the other charts are read-only, so use the filters there.
- Accounts, roles and the audit log separate users inside the app. On a shared machine, anyone with file access can read the files.

## Contact

Bugs, questions and ideas: [open an issue](https://github.com/AshrafSharif953/Waznoun/issues/new). That is the contact route for the project, and answers stay visible to everyone.

Reviews: if you have used Waznoun, tell us how it went through the [review form](https://github.com/AshrafSharif953/Waznoun/issues/new?template=feedback.yml) or in the [Feedback discussions](https://github.com/AshrafSharif953/Waznoun/discussions/categories/feedback-%D8%AA%D9%82%D9%8A%D9%8A%D9%85). Please do not paste real company or customer data.

## What the numbers do with returns and cancellations

- A **cancelled** order is not revenue: it is left out of revenue, profit, units and customers, and counted in the cancellation rate.
- A **return** is not a cancellation: its row carries a negative amount and stays in revenue, so the totals show the money that came back. The cleaning step that repairs stray minus signs leaves return rows alone.
- A row whose **status says returned but whose amount is positive**: the status column wins, so the amount is counted as money going back and comes off revenue. Nothing changes quietly: the report carries a line saying how many rows were treated this way and which file they came from, and the data-quality list shows the same count as its own item.
- Five wrong passwords inside fifteen minutes stop that user name for five minutes. The count is kept in the data folder, and a good password clears it.

## Privacy

- No tracking, no ads, no account. The only outbound calls the app makes on its own are the two anonymous counters described below, which carry the app version and nothing else and can be switched off.
- Desktop: your file stays on your machine, saved as a local project so a reload does not lose the work.
  Saved work lives in `%LOCALAPPDATA%\Waznoun` (`~/Library/Application Support/Waznoun` on macOS,
  `~/.local/share/waznoun` on Linux), not inside the program folder, so installing a new version or
  removing the app does not take it with it. Set `WAZNOUN_DATA` to put it somewhere else.
- Online: the file goes to the server for the session and is not saved.
- The optional AI model is opt-in, off by default, sends summary numbers only, and never raw rows.

## Development

```bash
pip install -r requirements-dev.txt
python -m pytest -q                      # 499 tests
python scripts/apptest_all_pages.py ar en # every page renders in both languages
```

Layout: `app.py` (Streamlit UI), `waznoun/` (cleaning, metrics, products, customers, anomalies, forecast, bridge, compare, reports, i18n, store, accounts), `tests/`, `installer/`, `scripts/`, `docs/`. CI builds the Windows app on every push to `main`, runs the tests, the page smoke test and the bundle check, then uploads the installer to a **draft** release. A draft is not public and the download button does not point at it: it is published by hand once the batch of changes in it is finished, and the release notes say what has and has not been tried on Windows.

## The build is not code signed

The Windows build is not signed with a paid certificate, so the first time you run it Windows shows a blue box: "Windows protected your PC". That is expected. It means Windows does not recognise the publisher, not that the file is unsafe.

To run it anyway:

1. Click **More info** in that box.
2. Click **Run anyway**.

If Windows marked the file as blocked after the download, right-click it, choose **Properties**, tick **Unblock** at the bottom, then run it.

If you would rather check before running: the whole source is in this repository, and the exe is built from it by GitHub Actions (`.github/workflows/build-windows.yml`), so the file you downloaded can be rebuilt from the same commit.

What is genuinely free: no free certificate makes SmartScreen trust a new unsigned exe. Signing needs a paid certificate, so the build stays unsigned and Windows will warn on first run: click **More info**, then **Run anyway**. Before running it, check the file against the SHA-256 in the release notes (`certutil -hashfile Waznoun-Setup-X.exe SHA256`). The source is closed since 0.69.3, so the honest way to check the arithmetic is the verification kit in `docs/verify/`, not reading the code.

## The counters

Two anonymous counters, and nothing else, so the usage numbers are real numbers and not guesses:

- **devices**: sent once, the first time this copy of the app runs, and never again. That is the number of devices, so opening the app ten times a day still counts once.
- **reports**: sent each time the user builds a report (PDF, Excel, CSV, the executive brief or the decisions page). A report made is the real measure of use; opening the app is not.

Each request carries the app version in the user agent and nothing else: no file name, no file content, no customer, no name, no device id, no cookie, no session id, and no IP address is kept by us. The anonymous hash that lets the app recognise its own device stays on the machine and is never part of a request. Requests run in a background thread, are never retried in the same run, and every failure is swallowed, so the app behaves exactly the same with no internet or with the counter service down. The in-app privacy page says the same thing in all five languages.

They point at a free counter service (`https://abacus.jasoncameron.dev/hit/rasdix/devices` and `.../reports`); the numbers are read from `https://abacus.jasoncameron.dev/get/rasdix/devices` and `.../get/rasdix/reports`. To turn them off, or to point them somewhere you control:

```
set WAZNOUN_COUNTER=off               # nothing is sent at all
set WAZNOUN_COUNTER_BASE=             # an empty base also turns them off
set WAZNOUN_COUNTER_BASE=https://your-own-endpoint/hit/rasdix
set WAZNOUN_OPEN_COUNTER=off          # the older switch still works
set WAZNOUN_OPEN_COUNTER_URL=         # the older override still works (device event only)
```

## Licence

Free to use, closed source. Install it and use it; do not copy, modify or redistribute it. No paid version, no licence key. Releases up to and including 0.69.x were published under MIT and stay MIT for anyone who obtained them then. See [LICENSE](LICENSE), [Terms of use](docs/legal/terms.en.md) and [Privacy policy](docs/legal/privacy.en.md).

---

## بالعربي

Waznoun بيحوّل ملف مبيعاتك (إكسل أو CSV) لإجابات واضحة وتقرير تقدر تسلّمه لحد.

- **بينضّف الملف بضغطة**: مسافات، تكرارات، صفوف من غير تاريخ أو إيراد، أرقام سالبة غلط، قيم متطرفة لكل عمود (تسيبها / تحدّها / تستبدلها بالوسيط / تشيلها)، وأسماء المنتج المكتوبة بأكتر من طريقة بتتوحد — ولو نفس المنتج مكتوب عربي وإنجليزي بتجمعهم بنفسك في سطر واحد.
- **بيحلّل**: إيراد وربح وهامش وعملاء ومنتجات، ساعات الذروة، أحداث غير عادية، سبب تغيّر الإيراد، توقعات للفترة الجاية بحدود خطأ حقيقية، سيناريوهات، قرارات، ومتابعة.
- **بيقارن فترتين** على نفس العملاء ونفس المنتجات ونفس أيام الأسبوع.
- **مستهدفات وموازنة**: تكتب المستهدف مرة (إيراد/ربح/هامش/طلبات/متوسط طلب) والفرق بيظهر في النظرة العامة، ولكل شهر موازنة جنب اللي حصل فعلًا.
- **الخصومات**: الفلوس اللي اتنازلت عنها، والهامش على المبيعات المخصومة مقابل اللي بدون خصم، والمنتجات اللي الخصم فيها أكبر، والسطور اللي خصم كبير سابها من غير ربح — والإيراد مش بيتخصم منه الخصم من غير ما تقول.
- **ملفات استيراد محفوظة**: ربط الأعمدة اللي عملته مرة بيتحفظ باسم وبيتعرض عليك تاني لما نفس الملف يجي.
- **قنوات البيع والمندوبين**: إيراد وربح وهامش وطلبات ومتوسط طلب ونصيب كل قناة وكل مندوب، لو الأعمدة موجودة في الملف.
- **نقطة التعادل**: تكتب تكلفة إنك تفضل شغال، والبرنامج يقولك الإيراد اللي محتاجه لتغطيتها بالهامش اللي ملفك حققه فعلًا. مفيش عمود تكلفة؟ مفيش تقدير.
- **قيمة العميل**: كل عميل بيجيب قد إيه على مدى 12 شهر، على أساس فعليًا بيرجع كل قد إيه.
- **قفزة في الخصم**: يوم اتنازلت فيه عن نسبة أكبر بكتير من المعتاد، بتظهر مع الأحداث غير العادية.
- **بيطلّع تقرير** PDF عربي أو إنجليزي، وإكسل فيه صفحة التغييرات، وأسماء العملاء ممكن تتخفى.
- **بيقول الحقيقة عن الأرقام**: لو فيه صفوف بعملة تانية مش داخلة في الحساب، أو صفوف ملهاش تكلفة، التقرير بيقول كده بالنص.
- **بيوريك التسوية قبل التحليل**: الصفوف والإيراد والتكلفة والصافي قبل التنضيف وبعده، جنب بعض، وعدد الصفوف اللي اتشالت ولكل سبب.
- **بيستورد لوحده كل أسبوع** من نفس المصدر لو فعّلت الخيار: نسخة بتاريخ لكل استيراد، وسجل بكل استيراد، والملف اللي بتشتغل عليه ما بيتغيّرش من غير موافقتك.
- **رمضان والعيد جوه التوقع**: محسوبين أوفلاين من التقويم الهجري، وبيتستخدموا بس لو البيانات فيها موسمين على الأقل واختبار آخر موسم أثبت إنهم بيحسّنوا التوقع — والصفحة بتقول أي حالة حصلت. التواريخ الهجرية ممكن تفرق يوم عن الرؤية المعلنة.

**تشغيل ويندوز**: من صفحة [Releases](https://github.com/AshrafSharif953/Waznoun/releases/latest) نزّل `Waznoun-Setup-<version>.exe` ودوس عليه دبل كليك، أو نزّل الـ zip وفكّه وشغّل `Waznoun.exe`. البرنامج بيشتغل أوفلاين وبيحتفظ بالملف على جهازك.

**أونلاين للتجربة**: https://rasdix.streamlit.app/ أو https://rasdix-app.onrender.com/ — الملف بيروح للسيرفر للجلسة بس، ومفيش حاجة بتتحفظ. السيرفر مجاني، فأول تحميل ممكن ياخد لحد دقيقة وهو بيصحى.

**الحدود**: نسخة ويندوز اتجربت على جهاز ويندوز حقيقي يوم 5 ديسمبر (التنصيب اشتغل والبرنامج فتح واشتغل)، وأي نسخة أحدث بتتنشر قبل ما حد يفتحها — وكل إصدار بيقول إيه اللي اتجرب وإيه اللي لسه. الملفات مش موقّعة (ويندوز هيطلع تحذير أول مرة). التوقعات تقديرات إحصائية مش ضمانات.

الترخيص: مجاني للاستخدام والكود مغلق. ينفع تنزّله وتستخدمه، وممنوع تنسخه أو تعدله أو تعيد توزيعه. مفيش نسخة مدفوعة ولا مفتاح ترخيص. الإصدارات لحد 0.69.x اتنشرت بترخيص MIT وفضلت MIT لأي حد خدها وقتها. التفاصيل: [الترخيص](LICENSE)، [شروط الاستخدام](docs/legal/terms.ar.md)، [سياسة الخصوصية](docs/legal/privacy.ar.md).
