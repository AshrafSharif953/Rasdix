import io

import numpy as np
import pandas as pd
import pytest

from waznoun import anomaly, assistant, cleaning, customers, forecast, i18n, insights, loader, metrics, products, reports, schema


# ---- schema
def test_mapping_english(raw):
    m = schema.detect_mapping(raw)
    assert m["date"] == "date" and m["revenue"] == "revenue" and m["customer"] == "customer_id" and m["payment"] == "payment_method"


def test_mapping_arabic():
    df = pd.DataFrame({"التاريخ": ["2025-01-01"], "المنتج": ["a"], "الكمية": [2], "السعر": [10], "المدينة": ["x"], "الحالة": ["ملغي"]})
    m = schema.detect_mapping(df)
    assert m["date"] == "التاريخ" and m["product"] == "المنتج" and m["quantity"] == "الكمية" and m["price"] == "السعر" and m["city"] == "المدينة"
    f = schema.standardize(df, m)
    assert f["revenue"].iloc[0] == 20 and bool(f["cancelled"].iloc[0])


def test_cost_is_total_not_unit(frame, raw):
    # the demo file stores total line cost; profit must equal revenue - cost from the file
    assert np.isclose(frame["profit"].sum(), (raw["revenue"] - raw["cost"]).sum())


def test_cost_is_unit_when_named_unit():
    df = pd.DataFrame({"date": ["2025-01-01"] * 3, "price": [10, 10, 10], "quantity": [1, 2, 3], "unit cost": [6, 6, 6]})
    f = schema.standardize(df, schema.detect_mapping(df))
    assert list(f["profit"]) == [4, 8, 12]


def test_number_parsing():
    s = pd.Series(["1,234.50", "1.234,50", "٣٫٥", "EGP 12", "bad", "12,5"])
    out = schema.to_number(s).tolist()
    assert out[0] == 1234.5 and out[1] == 1234.5 and out[2] == 3.5 and out[3] == 12
    assert np.isnan(out[4]) and out[5] == 12.5


def test_date_parsing_variants():
    assert schema.parse_dates(pd.Series(["2025-03-04", "2025-03-05"])).iloc[0] == pd.Timestamp("2025-03-04")
    assert schema.parse_dates(pd.Series(["25/12/2025", "26/12/2025"])).iloc[0] == pd.Timestamp("2025-12-25")
    assert schema.parse_dates(pd.Series([45000, 45001])).iloc[0].year == 2023


# ---- loader and security
def test_loader_rejects_bad_types():
    for name in ("a.exe", "a.pdf", "a.xls", "a.zip", "a.js"):
        with pytest.raises(loader.LoadError):
            loader.load_bytes(name, b"x")


def test_loader_reads_json_xml_and_bad_payloads():
    js = b'{"data": [{"product": "A", "revenue": 10}, {"product": "B", "revenue": 20}]}'
    df = loader.load_bytes("a.json", js).df
    assert list(df["product"]) == ["A", "B"]
    xm = b"<rows><row><product>A</product><revenue>10</revenue></row><row><product>B</product><revenue>20</revenue></row></rows>"
    dx = loader.load_bytes("a.xml", xm).df
    assert list(dx["product"]) == ["A", "B"]
    for name, blob in (("a.json", b"{oops"), ("a.xml", b"<rows>"), ("a.parquet", b"nope")):
        with pytest.raises(loader.LoadError):
            loader.load_bytes(name, blob)


def test_loader_reads_parquet_when_pyarrow_is_present():
    pytest.importorskip("pyarrow")
    import io as _io
    import pandas as _pd
    buf = _io.BytesIO()
    _pd.DataFrame({"product": ["A", "B"], "revenue": [10, 20]}).to_parquet(buf, engine="pyarrow")
    df = loader.load_bytes("a.parquet", buf.getvalue()).df
    assert list(df["product"]) == ["A", "B"]


def test_loader_size_and_fake_excel():
    with pytest.raises(loader.LoadError) as e:
        loader.load_bytes("a.csv", b"a" * (loader.MAX_BYTES + 1))
    assert e.value.key == "file_too_big"
    with pytest.raises(loader.LoadError) as e:
        loader.load_bytes("a.xlsx", b"not a zip file")
    assert e.value.key == "bad_excel"
    with pytest.raises(loader.LoadError):
        loader.load_bytes("a.csv", b"")


def test_csv_encodings_and_delimiters():
    text = "التاريخ;المنتج;المبيعات\n2025-01-01;قهوة;10\n"
    for enc in ("utf-8", "utf-8-sig", "cp1256"):
        lf = loader.load_bytes("a.csv", text.encode(enc))
        assert list(lf.df.columns) == ["التاريخ", "المنتج", "المبيعات"]


def test_formulas_are_never_evaluated_and_exports_are_neutralized():
    from openpyxl import Workbook
    wb = Workbook()
    ws = wb.active
    ws.append(["date", "product", "revenue"])
    ws.append(["2025-01-01", "=1+1", 10])
    ws.append(["2025-01-02", "x", 20])
    ws["B2"].data_type = "s"          # a text cell that merely looks like a formula
    ws.append(["2025-01-03", '=HYPERLINK("http://evil","x")', 30])   # a real formula: must never run
    bio = io.BytesIO()
    wb.save(bio)
    lf = loader.load_bytes("a.xlsx", bio.getvalue())
    assert "http://evil" not in lf.df.to_csv()
    out = loader.neutralize_formulas(lf.df)
    assert str(out["product"].iloc[0]).startswith("'=")


def test_csv_injection_neutralized():
    df = pd.DataFrame({"a": ["=1+1", "+x", "-y", "@z", "ok"]})
    assert list(loader.neutralize_formulas(df)["a"]) == ["'=1+1", "'+x", "'-y", "'@z", "ok"]


# ---- cleaning
def test_messy_issues_detected(messy):
    keys = {i.key for i in cleaning.detect_issues(messy)}
    assert {"duplicate_rows", "bad_dates", "negative_values", "inconsistent_names", "missing_values"} <= keys


def test_cleaning_never_mutates_original(messy):
    before = messy.copy()
    out, log = cleaning.apply_cleaning(messy, {"drop_duplicates": True, "unify_names": ["city", "category"], "fix_negative": "abs", "drop_missing_dates": True})
    pd.testing.assert_frame_equal(before, messy)
    assert len(out) < len(messy) and log
    assert (out["price"].dropna() >= 0).all()
    assert out["category"].str.lower().nunique() == out["category"].nunique()


def test_health_score_orders(frame, messy):
    assert cleaning.health_score(frame)[0] > cleaning.health_score(messy)[0]


# ---- metrics
def test_kpis_exclude_cancelled(frame, raw):
    k = metrics.kpis(frame)
    live = raw[raw["status"] != "Cancelled"]
    assert np.isclose(k["revenue"], live["revenue"].sum())
    assert k["orders"] == live["order_id"].nunique()
    assert 0 < k["cancel_rate"] < 15


def test_growth_edge_cases():
    assert np.isnan(metrics.growth(1, 0)) and np.isnan(metrics.growth(float("nan"), 1))
    assert metrics.growth(150, 100) == 50


def test_missing_cost_means_nan_profit():
    df = pd.DataFrame({"date": pd.date_range("2025-01-01", periods=5), "revenue": [1, 2, 3, 4, 5]})
    f = schema.standardize(df, schema.detect_mapping(df))
    assert np.isnan(metrics.kpis(f)["profit"])


# ---- products, customers, anomalies, forecast
def test_products_find_planted_problems(frame):
    r = products.products_to_review(frame)
    assert "Smart Watch" in set(r.loc[r["reason"] == "losing_money", "product"])
    assert {"Webcam HD", "Wall Clock"} <= set(r.loc[r["reason"] == "low_margin", "product"])
    assert "Running Shoes" in set(r.loc[r["reason"] == "declining", "product"])


def test_customers_and_rfm(frame):
    ct = customers.customer_table(frame)
    rs = customers.repeat_summary(ct)
    assert rs["customers"] == frame.loc[~frame["cancelled"], "customer"].nunique()
    rf = customers.rfm(frame)
    assert set(rf["segment"]) <= {"champions", "loyal", "new", "at_risk", "lost", "potential"}
    assert rf[["R", "F", "M"]].min().min() >= 1 and rf[["R", "F", "M"]].max().max() <= 5


def test_anomalies_find_planted_events(frame):
    items = anomaly.detect_all(frame)
    spikes = [a for a in items if a.kind == "sales_spike" and a.when == pd.Timestamp("2025-11-28")]
    assert spikes and spikes[0].severity == "high"
    assert any(a.kind == "sales_drop" and pd.Timestamp("2025-06-05") <= a.when <= pd.Timestamp("2025-06-14") for a in items)
    assert any(a.kind == "price_shift" and a.subject == "Wireless Earbuds" for a in items)


def test_forecast_shape_and_bounds(frame):
    r = forecast.forecast_revenue(frame)
    assert r is not None and len(r.forecast) == 8
    assert (r.forecast["lower"] <= r.forecast["forecast"]).all() and (r.forecast["forecast"] <= r.forecast["upper"]).all()
    assert r.mape is not None and r.mape < 40


def test_forecast_short_history_is_honest():
    df = pd.DataFrame({"date": pd.date_range("2025-01-01", periods=10), "revenue": np.arange(10) + 5.0})
    f = schema.standardize(df, schema.detect_mapping(df))
    r = forecast.forecast_revenue(f)
    assert r.forecast.empty and r.warning == "not_enough_history"


# ---- assistant
@pytest.mark.parametrize("q,key", [
    ("ما إجمالي أرباحي؟", "scalar"), ("what is my total revenue", "scalar"), ("ما أفضل 5 منتجات من حيث الربح؟", "rank"),
    ("قارن مبيعات يناير وفبراير", "compare_months"), ("لماذا انخفضت المبيعات؟", "why_drop"), ("ما المنتجات التي تحتاج إلى مراجعة؟", "review"),
    ("اعمل لي ملخصاً لأداء المتجر", "summary"), ("توقع المبيعات القادمة", "forecast"), ("top 3 cities", "rank"), ("معدل الإلغاء", "scalar"),
])
def test_assistant_intents(frame, q, key):
    assert assistant.ask(q, frame).key == key


def test_assistant_numbers_come_from_data(frame):
    a = assistant.ask("ما إجمالي أرباحي؟", frame)
    assert np.isclose(a.params["value"], metrics.kpis(frame)["profit"])
    top = assistant.ask("top 5 products by profit", frame)
    assert len(top.table) == 5 and top.table["profit"].is_monotonic_decreasing


def test_assistant_refuses_to_guess(frame):
    assert not assistant.ask("what is the weather in Cairo", frame).ok
    no_cost = frame.drop(columns=["cost", "profit"])
    a = assistant.ask("what is my total profit", no_cost)
    assert a.key == "unavailable"


def test_assistant_never_executes_text(frame):
    a = assistant.ask("__import__('os').system('echo hacked')", frame)
    assert not a.ok


# ---- i18n and reports
def test_all_strings_exist_in_both_languages():
    assert set(i18n.EN) == set(i18n.AR)


def test_every_t_key_used_in_app_exists():
    import re
    src = open("app.py", encoding="utf-8").read()
    keys = set(re.findall(r'\bt\("([a-z0-9_]+)"', src)) | set(re.findall(r'tr\(lang\(\), "([a-z0-9_]+)"', src))
    keys = {k for k in keys if not k.endswith("_")}
    assert not (keys - set(i18n.EN)), keys - set(i18n.EN)


def test_recommendations_cite_numbers(frame):
    recs = insights.recommendations(frame)
    assert recs and any(r["key"] == "rec_losing" for r in recs)
    for lang in ("en", "ar"):
        for r in recs:
            assert "{" not in i18n.render_recommendation(lang, r)


@pytest.mark.parametrize("lang", ["en", "ar"])
def test_reports_build(frame, lang):
    pdf = reports.build_pdf(frame, lang, "EGP", "Demo & Co <test>", mask=True)
    assert pdf[:4] == b"%PDF" and len(pdf) > 5000
    xlsx = reports.build_excel(frame, lang, "EGP", mask=True)
    assert xlsx[:2] == b"PK"
    assert reports.build_csv(frame, mask=True).startswith(b"\xef\xbb\xbf")


def test_report_masks_customer_names(frame):
    d = reports.mask_customers(frame)
    assert d["customer"].str.startswith("C-").all()
    assert b"C1616" not in reports.build_csv(frame, mask=True)


def test_health_and_notes(frame):
    demo_df = frame
    from waznoun import health, insights
    h = health.health_score(demo_df)
    assert 0 <= h["score"] <= 100 and h["parts"]
    assert "trend" in insights.chart_notes(demo_df)
    assert not health.product_actions(demo_df).empty


def test_shop_tools(frame):
    from waznoun import shop
    assert "12" in shop.daily_summary(frame, "en") or len(shop.daily_summary(frame, "ar")) > 20
    assert not shop.stock_tools(frame).empty
    assert shop.goal_progress(frame, 1000)["target"] == 1000
    assert "expected" in shop.cash_outlook(frame, 100)
    assert len(shop.best_days(frame)) == 7


def test_sim_and_due(frame):
    from waznoun import shop
    p = frame["product"].iloc[0]
    r = shop.price_sim(frame, p, 10)
    assert r["new_rev"] >= 0
    shop.expected_today(frame)


def test_brief_and_quality(frame):
    from waznoun import brief, shop
    for lg in ("ar", "en"):
        pdf = brief.build_brief(frame, lg, "EGP", "Test")
        assert pdf[:4] == b"%PDF"
    assert "total" in shop.quality_report(frame)


import pytest as _pt


@_pt.mark.parametrize("q,key", [
    ("الدنيا ماشية ازاي الشهر ده", "summary"),
    ("ايه اللي بيخسرنا", "review"),
    ("هنبيع كام الشهر الجاي", "forecast"),
    ("مين احسن عميل عندنا", "rank"),
    ("كام اوردر اتلغى", None),
])
def test_egyptian_dialect(frame, q, key):
    a = assistant.ask(q, frame)
    assert a.ok
    if key:
        assert a.key.startswith(key) or a.key == key


def test_messy_header_and_totals():
    from waznoun import loader
    csv = "تقرير المبيعات,,,\n,,,\nالتاريخ,المنتج,الكمية,الايراد\n2025-01-01,شاي,2,100\n2025-01-02,سكر,1,50\nالإجمالي,,3,150\n"
    lf = loader.load_bytes("m.csv", csv.encode("utf-8"))
    assert list(lf.df.columns)[:2] == ["التاريخ", "المنتج"]
    assert len(lf.df) == 2


def test_debt_aging():
    from waznoun import debt
    import pandas as pd
    d = debt.aging(pd.DataFrame({"customer": ["A", "B", "", "C"], "amount": [100, 50, 10, 0], "due": ["2026-01-01", "2026-03-10", "2026-01-01", "2026-01-01"]}), "2026-03-15")
    assert list(d["customer"]) == ["A", "B"]
    assert d.iloc[0]["bucket"] == "d61_plus" and d.iloc[1]["bucket"] == "d1_30"
    assert debt.summary(d)["total"] == 150
    assert "100" in debt.reminder("A", 100, 5, "en")


def test_locales_consistent():
    import re
    from waznoun import i18n
    for code in ("fr", "es", "tr"):
        d = i18n.STRINGS[code]
        for k, v in d.items():
            assert k in i18n.EN, (code, k)
            assert set(re.findall(r"\{(\w+)", v)) == set(re.findall(r"\{(\w+)", i18n.EN[k])), (code, k)


def test_bridge_adds_up(frame):
    from waznoun import bridge
    b = bridge.bridge(frame)
    assert b is not None
    assert abs(b["volume"] + b["price"] + b["new"] + b["lost"] - b["total"]) < 1
    r = bridge.scenario(frame, 10, 0, 0, 0, 0)
    assert r["new_profit"] > r["profit"]
    assert bridge.tracker_summary(None)["n"] == 0


def test_detect_kind():
    from waznoun import schema
    assert schema.detect_kind(["Employee", "Salary", "Department"])[0] == "payroll"
    assert schema.detect_kind(["order_id", "product", "revenue", "quantity"])[0] == "sales"


def test_number_formatting_is_bidi_safe():
    from waznoun import i18n
    ar = i18n.fmt_money(-56774, "EGP", "ar")
    # the number is isolated left-to-right so the minus stays on the digits, and the unit sits outside it
    assert ar.startswith("\u2066") and "\u2069" in ar and ar.rstrip().endswith("جنيه")
    assert "-" not in ar and "\u2212" in ar
    assert ar.index("\u2066") < ar.index("\u2212") < ar.index("56,774")
    pct = i18n.fmt_pct(-5.4, lang="ar")
    # a percentage is a pure number, so it is isolated left-to-right: -5.4% must not become 5.4%-
    assert pct.startswith("\u2066") and pct.endswith("\u2069") and "\u2212" in pct and "-" not in pct
    # English stays plain
    assert i18n.fmt_money(250000, "EGP", "en") == "250,000 EGP"
    assert i18n.fmt_pct(-5.4) == "\u22125.4%"


def test_singular_plural_and_goal_wording():
    from waznoun import i18n
    one = i18n.tr("en", "hero_loss", n=1)
    assert "product(s)" not in one and "1 product is" in one
    many = i18n.tr("en", "hero_loss", n=3)
    assert "product(s)" not in many and "products" in many
    assert "so far" not in i18n.tr("en", "goal_done", got="1", pct="50")
    assert "لحد دلوقتي" not in i18n.tr("ar", "goal_done", got="1", pct="50")


def test_locales_have_matching_placeholders():
    import string
    from waznoun import i18n

    def fields(s):
        return sorted({f for _, f, _, _ in string.Formatter().parse(s) if f})

    for lang, d in i18n.STRINGS.items():
        for k, en in i18n.EN.items():
            if k not in d:
                continue
            assert fields(d[k]) == fields(en), (lang, k, fields(d[k]), fields(en))


def test_all_locales_are_complete():
    from waznoun import i18n
    for lang in ("ar", "fr", "es", "tr"):
        missing = [k for k in i18n.EN if k not in i18n.STRINGS[lang]]
        assert missing == [], (lang, missing[:10])

# ---- peak hours
def test_parse_hours_variants():
    h = schema.parse_hours(pd.Series(["13:45", "1:45 PM", "١٣:٤٥", "07:05", "23:59"]))
    assert list(h) == [13, 13, 13, 7, 23]


def test_parse_hours_numeric_and_fraction():
    assert list(schema.parse_hours(pd.Series([14, 9, 22]))) == [14, 9, 22]
    assert list(schema.parse_hours(pd.Series([0.5, 0.75]))) == [12, 18]


def test_peak_hours(frame):
    from waznoun import peak
    assert peak.has_time(frame)
    g = peak.by_hour(frame)
    assert len(g) == 24
    assert abs(g["share"].sum() - 1) < 1e-6
    s = peak.summary(frame)
    assert 17 <= s["peak_hour"] <= 22
    dp = peak.dayparts_frame(frame)
    assert list(dp["dp"]) == ["dp_morning", "dp_afternoon", "dp_evening", "dp_night"]
    assert abs(dp["revenue"].sum() - s["total"]) < 1
    best = peak.best_slot(frame)
    assert 0 <= best["weekday"] <= 6 and 0 <= best["hour"] <= 23


def test_peak_absent_without_time(frame):
    from waznoun import peak
    bare = frame.drop(columns=["hour"])
    assert not peak.has_time(bare)
    assert peak.by_hour(bare).empty
    assert peak.summary(bare) is None

# ---- variance bridge must reconcile
def _mini(rows):
    d = pd.DataFrame(rows, columns=["date", "product", "quantity", "revenue"])
    d["date"] = pd.to_datetime(d["date"])
    d["cancelled"] = False
    return d


def test_bridge_steps_reconcile_on_sample(frame):
    from waznoun import bridge
    b = bridge.bridge(frame)
    assert b is not None
    steps = b["volume"] + b["price"] + b["new"] + b["lost"]
    assert abs(steps - b["total"]) < 1.0
    assert abs(b["check"]) < 1.0


def test_bridge_decomposition_with_new_and_lost_products():
    from waznoun import bridge
    d = _mini([("2025-01-05", "A", 10, 100.0), ("2025-01-06", "B", 5, 50.0),
               ("2025-02-27", "A", 12, 132.0), ("2025-02-28", "C", 4, 40.0)])
    b = bridge.bridge(d)
    assert b is not None
    assert b["total"] == 22.0
    assert round(b["volume"], 2) == 20.0
    assert round(b["price"], 2) == 12.0
    assert round(b["new"], 2) == 40.0
    assert round(b["lost"], 2) == -50.0
    assert abs(b["check"]) < 1e-6


# ---- import: date order and currency come from the file
def test_date_order_detection():
    m = {"date": "date"}
    assert schema.date_order(pd.DataFrame({"date": ["01/02/2025", "03/04/2025"]}), m)["state"] == "ambiguous"
    assert schema.date_order(pd.DataFrame({"date": ["25/12/2025"]}), m)["state"] == "dmy"
    assert schema.date_order(pd.DataFrame({"date": ["12/25/2025"]}), m)["state"] == "mdy"
    assert schema.date_order(pd.DataFrame({"date": ["2025-12-25"]}), m)["state"] == "iso"
    assert schema.date_order(pd.DataFrame({"date": ["01/02/2025", "25/12/2025"]}), m)["state"] == "dmy"


def test_date_order_choice_changes_the_month():
    d = pd.DataFrame({"date": ["01/02/2025", "01/03/2025"], "revenue": ["10", "20"]})
    m = {"date": "date", "revenue": "revenue"}
    a = schema.standardize(d, m, dayfirst=True)["date"]
    b = schema.standardize(d, m, dayfirst=False)["date"]
    assert a.iloc[0].month == 2
    assert b.iloc[0].month == 1


def test_detect_currency_from_the_file():
    assert schema.detect_currency(pd.DataFrame({"الإجمالي (ج.م)": [1, 2]})) == "EGP"
    assert schema.detect_currency(pd.DataFrame({"amount": ["$12", "$14"]})) == "USD"
    assert schema.detect_currency(pd.DataFrame({"amount": [1, 2]})) == ""
    assert schema.detect_currency(pd.DataFrame({"product": ["Water Bottle", "Little Lamp"]})) == ""
    assert schema.detect_currency(pd.DataFrame({"total": ["12 EGP"]})) == "EGP"


# ---- templates for files that are not sales
def test_template_summary_on_expenses_file():
    from pathlib import Path as _P
    from waznoun import templates
    raw = pd.read_csv(_P(__file__).resolve().parents[1] / "data" / "sample_expenses.csv")
    kind, conf = schema.detect_kind(raw.columns)
    assert kind == "invoices" and conf >= 0.5
    fr = schema.standardize(raw, schema.detect_mapping(raw))
    s = templates.summary(fr, raw)
    assert s["records"] == len(raw)
    assert s["money"] > 0
    assert s["group_field"] == "category"
    assert not s["top"].empty
    assert s["top"]["amount"].is_monotonic_decreasing


def test_template_monthly_and_change():
    from waznoun import templates
    d = pd.DataFrame({"date": pd.to_datetime(["2025-01-05", "2025-01-20", "2025-02-05", "2025-02-20"]),
                      "revenue": [100.0, 100.0, 150.0, 150.0], "cancelled": [False] * 4})
    m = templates.monthly(d)
    assert len(m) == 2
    assert round(templates.change(d), 1) == 50.0


# ---- decision layer
def test_decisions_are_ranked_by_money(frame, raw):
    from waznoun import decisions
    items = decisions.rank(frame, raw, 5)
    assert 1 <= len(items) <= 5
    # one scale per kind: money leaving now, then exposure, then past spend; biggest first inside each
    order = {"loss": 0, "exposure": 1, "past": 2}
    kinds = [order[i.get("kind", "exposure")] for i in items]
    assert kinds == sorted(kinds)
    for k in set(kinds):
        amounts = [i["amount"] for i in items if order[i.get("kind", "exposure")] == k]
        assert amounts == sorted(amounts, reverse=True)
    assert sum(1 for i in items if i["level"] == "risk") <= 2
    keys = {i["key"] for i in items}
    assert keys <= {"dec_losing", "dec_cancel", "dec_declining", "dec_at_risk", "dec_change", "dec_top_group"}
    for it in items:
        assert i18n.tr("en", it["key"], **{k: "x" for k in it["params"]}) != it["key"]


def test_decisions_work_for_a_non_sales_file():
    from pathlib import Path as _P
    from waznoun import decisions
    raw = pd.read_csv(_P(__file__).resolve().parents[1] / "data" / "sample_expenses.csv")
    fr = schema.standardize(raw, schema.detect_mapping(raw))
    items = decisions.rank(fr, raw, 5)
    assert items and items[0]["key"] in ("dec_top_group", "dec_change")


def test_decisions_pdf_builds_in_both_languages(frame, raw):
    from waznoun import brief
    for lang in ("ar", "en"):
        pdf = brief.build_decisions(frame, lang, "EGP", raw)
        assert pdf[:5] == b"%PDF-"
        assert len(pdf) > 2000

# ---- peak hours
def test_parse_hours_variants():
    h = schema.parse_hours(pd.Series(["13:45", "1:45 PM", "١٣:٤٥", "07:05", "23:59"]))
    assert list(h) == [13, 13, 13, 7, 23]


def test_parse_hours_numeric_and_fraction():
    assert list(schema.parse_hours(pd.Series([14, 9, 22]))) == [14, 9, 22]
    assert list(schema.parse_hours(pd.Series([0.5, 0.75]))) == [12, 18]


def test_peak_hours(frame):
    from waznoun import peak
    assert peak.has_time(frame)
    g = peak.by_hour(frame)
    assert len(g) == 24
    assert abs(g["share"].sum() - 1) < 1e-6
    s = peak.summary(frame)
    assert 17 <= s["peak_hour"] <= 22
    dp = peak.dayparts_frame(frame)
    assert list(dp["dp"]) == ["dp_morning", "dp_afternoon", "dp_evening", "dp_night"]
    assert abs(dp["revenue"].sum() - s["total"]) < 1
    best = peak.best_slot(frame)
    assert 0 <= best["weekday"] <= 6 and 0 <= best["hour"] <= 23


def test_peak_absent_without_time(frame):
    from waznoun import peak
    bare = frame.drop(columns=["hour"])
    assert not peak.has_time(bare)
    assert peak.by_hour(bare).empty
    assert peak.summary(bare) is None
