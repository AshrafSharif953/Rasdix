"""The numbers have to be right, not just present.

One small frame with every awkward case in it, and every figure worked out by hand in the comments:
a return, a cancellation, an order split over two rows, a customer who left, a zero-cost row. If the
app ever changes what revenue, profit, orders or the cancellation rate mean, one of these fails.
"""
import pandas as pd
import pytest

from waznoun import cleaning, metrics, schema, store


def frame(**over):
    rows = [
        # order, date, product, qty, price, cost, status, customer, revenue, profit
        dict(order_id="o1", date="2025-01-01", product="A", quantity=2, price=100, cost=60,
             status="Completed", customer="c1", revenue=200, profit=80),
        dict(order_id="o1", date="2025-01-01", product="B", quantity=1, price=50, cost=20,
             status="Completed", customer="c1", revenue=50, profit=30),
        dict(order_id="o2", date="2025-01-02", product="A", quantity=3, price=100, cost=60,
             status="Completed", customer="c2", revenue=300, profit=120),
        dict(order_id="o3", date="2025-01-03", product="A", quantity=-1, price=100, cost=60,
             status="Returned", customer="c2", revenue=-100, profit=-40),
        dict(order_id="o4", date="2025-01-04", product="C", quantity=1, price=80, cost=30,
             status="Cancelled", customer="c3", revenue=80, profit=50),
        dict(order_id="o5", date="2025-01-05", product="D", quantity=1, price=40, cost=25,
             status="Completed", customer="c4", revenue=40, profit=15),
    ]
    df = pd.DataFrame(rows)
    for k, v in over.items():
        df[k] = v
    return schema.standardize(df, schema.detect_mapping(df))


def test_revenue_profit_orders_and_cancellation_are_the_hand_counted_numbers():
    k = metrics.kpis(frame())
    # live revenue: 200 + 50 + 300 - 100 (the return) + 40 = 490; the cancelled 80 is not revenue
    assert k["revenue"] == pytest.approx(490)
    # live profit: 80 + 30 + 120 - 40 + 15 = 205
    assert k["profit"] == pytest.approx(205)
    # four live orders: o1 (two rows), o2, o3, o5
    assert k["orders"] == 4
    assert k["aov"] == pytest.approx(490 / 4)
    assert k["margin"] == pytest.approx(205 / 490 * 100)
    # one cancelled order out of five
    assert k["cancel_rate"] == pytest.approx(20.0)
    assert k["customers"] == 3          # c1, c2, c4: c3 only cancelled
    assert k["units"] == pytest.approx(6)   # 2 + 1 + 3 - 1 + 1


def test_a_return_stays_negative_when_negative_values_are_repaired():
    """A return is money going back. The repair must not turn it into a sale."""
    out, _rep, log = cleaning.auto_clean(frame())
    live = out[~out["cancelled"]]
    assert live["revenue"].sum() == pytest.approx(490)        # unchanged, not 690
    assert (out.loc[out["order_id"] == "o3", "revenue"] == -100).all()
    assert any(str(x).startswith("kept_returns") for x in log)


def test_a_negative_row_that_is_not_a_return_is_repaired():
    """The other side of it: a stray minus on a normal sale is a typo and is fixed."""
    df = frame()
    df.loc[df["order_id"] == "o2", "revenue"] = -300      # a minus on a normal sale: quantity stays positive
    out, log = cleaning.apply_cleaning(df, {"fix_negative": "abs"})
    assert out.loc[out["order_id"] == "o2", "revenue"].iloc[0] == 300
    assert any(str(x).startswith("fix_negative") for x in log)


def test_cleaning_text_does_not_move_the_money():
    """Whitespace and name unification change labels, never revenue."""
    df = frame()
    df.loc[df["order_id"] == "o2", "product"] = " A "
    before = df["revenue"].sum()
    out, _log = cleaning.apply_cleaning(df, {"trim_text": True, "unify_names": ["product"]})
    assert out["revenue"].sum() == pytest.approx(before)
    assert (out["product"] == "A").any()


def test_an_exact_duplicate_row_is_removed_and_counted_in_the_log():
    df = pd.concat([frame(), frame().iloc[[0]]], ignore_index=True)
    out, log = cleaning.apply_cleaning(df, {"drop_duplicates": True})
    assert len(out) == len(df) - 1
    assert out[~out["cancelled"]]["revenue"].sum() == pytest.approx(490)   # the double-counted 200 is gone
    assert any("duplicate" in str(x) for x in log)


def test_the_reconciliation_names_every_row_it_removed():
    from waznoun import reconcile

    df = pd.concat([frame(), frame().iloc[[0]]], ignore_index=True)
    out, log = cleaning.apply_cleaning(df, {"drop_duplicates": True})
    rec = reconcile.build(df, out, out, log)
    removed = len(df) - len(out)
    assert removed == 1
    assert rec["before"]["rows"] - sum(n for _, n in rec["removed"]) == rec["after"]["rows"]
    assert rec["ok"] is True


def test_no_cost_column_means_no_invented_profit():
    """Without cost there is no profit, and the app must say that instead of showing revenue as profit."""
    df = frame().drop(columns=["cost", "profit"])
    k = metrics.kpis(df)
    assert k["revenue"] == pytest.approx(490)
    assert k["profit"] != k["profit"]          # NaN: unknown, not equal to revenue


def raw_frame():
    """The same six rows before standardize, so the return can be written the wrong way round."""
    return pd.DataFrame([
        dict(order_id="o1", date="2025-01-01", product="A", quantity=2, price=100, cost=60,
             status="Completed", customer="c1", revenue=200, profit=80),
        dict(order_id="o2", date="2025-01-02", product="A", quantity=3, price=100, cost=60,
             status="Completed", customer="c2", revenue=300, profit=120),
        dict(order_id="o3", date="2025-01-03", product="A", quantity=1, price=100, cost=60,
             status="Returned", customer="c2", revenue=100, profit=40),
    ])


def test_a_return_written_with_a_positive_amount_is_counted_as_money_back():
    """The status column is the truth: the amount goes out of revenue, and the row is marked."""
    df = raw_frame()
    out = schema.standardize(df, schema.detect_mapping(df))
    row = out[out["order_id"] == "o3"].iloc[0]
    assert row["revenue"] == pytest.approx(-100)
    assert row["profit"] == pytest.approx(-40)
    assert row["quantity"] == pytest.approx(-1)
    assert bool(row[schema.RETURN_FIX_COL]) is True
    assert int(out[schema.RETURN_FIX_COL].sum()) == 1
    # 200 + 300 - 100 = 400, not 600
    assert metrics.kpis(out)["revenue"] == pytest.approx(400)


def test_a_return_already_written_negative_is_left_alone_and_not_flagged():
    out = frame()
    assert int(out[schema.RETURN_FIX_COL].sum()) == 0
    assert (out.loc[out["order_id"] == "o3", "revenue"] == -100).all()


def test_the_issue_list_names_the_rows_that_needed_the_return_sign_fix():
    df = raw_frame()
    out = schema.standardize(df, schema.detect_mapping(df))
    hit = [i for i in cleaning.detect_issues(out) if i.key == "return_positive"]
    assert hit and hit[0].count == 1


def test_an_old_saved_project_gets_the_same_return_fix_when_it_is_opened():
    df = raw_frame()
    df["cancelled"] = False          # what an old project stored: no returned column at all
    data = store._upgrade({"raw": df.copy(), "clean": df.copy()})
    for key in ("raw", "clean"):
        got = data[key]
        assert int(got[schema.RETURN_FIX_COL].sum()) == 1
        assert got.loc[got["order_id"] == "o3", "revenue"].iloc[0] == pytest.approx(-100)
    # opening it a second time must not flip the same row back to positive
    again = store._upgrade(data)
    assert again["raw"].loc[again["raw"]["order_id"] == "o3", "revenue"].iloc[0] == pytest.approx(-100)


def test_a_row_with_a_negative_revenue_but_a_positive_profit_is_still_marked_and_reported():
    """The note counts rows whose numbers changed, not only rows whose revenue was positive."""
    df = raw_frame()
    df.loc[df["order_id"] == "o3", "revenue"] = -100
    out = schema.standardize(df, schema.detect_mapping(df))
    row = out[out["order_id"] == "o3"].iloc[0]
    assert row["revenue"] == pytest.approx(-100)      # already the right way round
    assert row["profit"] == pytest.approx(-40)        # this one was not
    assert row["quantity"] == pytest.approx(-1)
    assert bool(row[schema.RETURN_FIX_COL]) is True
    hit = [i for i in cleaning.detect_issues(out) if i.key == "return_positive"]
    assert hit and hit[0].count == 1


def test_an_empty_or_missing_status_is_not_a_return_and_does_not_break_anything():
    df = raw_frame()
    df.loc[df["order_id"] == "o3", "status"] = None
    out = schema.standardize(df, schema.detect_mapping(df))
    assert not bool(out.loc[out["order_id"] == "o3", "returned"].iloc[0])
    assert out.loc[out["order_id"] == "o3", "revenue"].iloc[0] == pytest.approx(100)
    assert int(out[schema.RETURN_FIX_COL].sum()) == 0


def test_an_old_project_that_happens_to_have_a_column_called_return_sign_fixed_still_gets_fixed():
    """A user file could carry that name; the upgrade must not mistake it for proof the fix was done."""
    df = raw_frame()
    df["cancelled"] = False
    df["return_sign_fixed"] = False
    data = store._upgrade({"raw": df.copy(), "clean": df.copy()})
    got = data["raw"]
    assert got.loc[got["order_id"] == "o3", "revenue"].iloc[0] == pytest.approx(-100)
    assert bool(got.loc[got["order_id"] == "o3", schema.RETURN_FIX_COL].iloc[0]) is True


def test_a_status_that_denies_a_return_is_not_read_as_a_return():
    df = raw_frame()
    df.loc[df["order_id"] == "o3", "status"] = "غير مرتجع"
    out = schema.standardize(df, schema.detect_mapping(df))
    assert not bool(out.loc[out["order_id"] == "o3", "returned"].iloc[0])
    assert out.loc[out["order_id"] == "o3", "revenue"].iloc[0] == pytest.approx(100)
    df.loc[df["order_id"] == "o3", "status"] = "Not returned"
    out = schema.standardize(df, schema.detect_mapping(df))
    assert not bool(out.loc[out["order_id"] == "o3", "returned"].iloc[0])


def test_the_column_normaliser_gives_the_same_answer_as_the_one_row_version():
    """The fast pass and the old per-row function must agree on every awkward status, or a project can
    read one way on import and another way when it is opened again."""
    corpus = ["Returned", "مرتجع", "مردود", "غير مرتجع", "  Completed  ", "a_b", "a.b", "a  b", "a _ b",
              "مُرتجع", "Retourné", "İade", "", " ", "Cancelled", "ملغي", None]
    fast = schema._norm_series(pd.Series(corpus, dtype="object"))
    slow = [schema._norm(v) for v in corpus]
    for got, want, raw in zip(fast.tolist(), slow, corpus):
        if raw is None:
            assert got is pd.NA or got is None or (isinstance(got, float) and got != got)
        else:
            assert got == want, (raw, got, want)
