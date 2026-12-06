"""Products bought together: lift over chance, and no pair invented from two coincidences."""
import pandas as pd

from waznoun import affinity


def _orders(rows):
    return pd.DataFrame(rows, columns=["order_id", "product", "revenue"])


def _three_shared_orders():
    return _orders([
        ("o1", "A", 10), ("o1", "B", 10),
        ("o2", "A", 10), ("o2", "B", 10),
        ("o3", "A", 10), ("o3", "B", 10),
        ("o4", "C", 10),
        ("o5", "A", 10),
    ])


def test_lift_says_whether_the_pair_beats_chance():
    t = affinity.pairs(_three_shared_orders(), min_orders=3)
    assert list(t.columns) == affinity.COLS
    row = t.iloc[0]
    assert (row["a"], row["b"]) == ("A", "B")
    assert row["orders"] == 3
    assert round(row["support"], 4) == 0.6               # 3 of the 5 orders
    assert round(row["lift"], 2) == 1.25                 # 0.6 / (0.8 * 0.6)


def test_a_pair_needs_enough_shared_orders():
    assert affinity.pairs(_three_shared_orders(), min_orders=4).empty


def test_without_an_order_id_the_customer_and_the_day_make_the_basket():
    df = pd.DataFrame({
        "customer": ["X", "X", "Y", "Z"],
        "date": pd.to_datetime(["2026-01-05", "2026-01-05", "2026-01-06", "2026-01-07"]),
        "product": ["A", "B", "A", "B"],
    })
    t = affinity.pairs(df, min_orders=1)
    assert len(t) == 1 and t.iloc[0]["orders"] == 1


def test_no_way_to_group_means_no_pairs():
    df = pd.DataFrame({"product": ["A", "B"], "revenue": [1.0, 2.0]})
    assert affinity.pairs(df).empty
    assert affinity.summary(affinity.pairs(df))["pairs"] == 0


def test_a_single_product_per_order_gives_nothing():
    df = _orders([("o1", "A", 1), ("o2", "B", 1)])
    assert affinity.pairs(df, min_orders=1).empty


def test_cancelled_rows_are_not_a_basket():
    df = _three_shared_orders()
    df["cancelled"] = df["order_id"] == "o3"
    t = affinity.pairs(df, min_orders=3)
    assert t.empty                                          # only two shared orders are left


def test_summary_names_the_strongest_pair():
    s = affinity.summary(affinity.pairs(_three_shared_orders(), min_orders=3))
    assert s["pairs"] == 1 and s["above_chance"] == 1
    assert s["best"]["a"] == "A" and s["best"]["b"] == "B"
