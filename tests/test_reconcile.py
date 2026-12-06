"""The reconciliation always adds up: every removed row sits under a reason."""
import pandas as pd

from waznoun import cleaning, reconcile


def _frame():
    d = pd.to_datetime(["2025-01-01", "2025-01-02", "2025-01-02", None, "2025-01-04", "2025-01-05"])
    return pd.DataFrame({"date": d, "product": ["a", "b", "b", "c", "d", "e"], "quantity": [1.0] * 6,
                         "revenue": [100.0, 200.0, 200.0, 50.0, None, -30.0],
                         "cost": [60.0, 100.0, 100.0, 20.0, 10.0, 10.0]}).assign(profit=lambda x: x.revenue - x.cost)


def test_reasons_add_up_to_rows_removed():
    f = _frame()
    out, rep, log = cleaning.auto_clean(f)
    r = reconcile.build(f, out, out, log)
    removed = sum(n for _, n in r["removed"])
    assert r["before"]["rows"] - removed == r["after"]["rows"]
    assert r["ok"]
    keys = dict(r["removed"])
    assert keys.get("dups") == 1 and keys.get("dates") == 1 and keys.get("revenue") == 1
    assert ("negatives", 1) in r["changed"]


def test_unnamed_removal_goes_under_other_not_lost():
    f = _frame()
    smaller = f.iloc[:4]
    r = reconcile.build(f, smaller, smaller, [])
    assert dict(r["removed"]) == {"other": 2} and r["ok"]


def test_currency_rows_are_counted_separately():
    f = _frame()
    r = reconcile.build(f, None, f.iloc[:4], [], currency_left_out=2)
    assert r["ok"] and r["analysed"]["rows"] == 4 and r["removed"] == []


def test_mismatch_is_flagged():
    f = _frame()
    r = reconcile.build(f, f, f.iloc[:3], [], currency_left_out=1)
    assert not r["ok"]


def test_totals_leave_cancelled_out_of_money_but_keep_the_row():
    f = _frame()
    f["cancelled"] = [False, True, False, False, False, False]
    t = reconcile.totals(f)
    assert t["rows"] == 6 and t["cancelled"] == 1 and t["revenue"] == 100 + 200 + 50 - 30


def test_no_cost_column_gives_none_not_zero():
    t = reconcile.totals(pd.DataFrame({"revenue": [1.0, 2.0]}))
    assert t["cost"] is None and t["net"] is None
