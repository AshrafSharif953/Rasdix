"""The five-line status block: the numbers, and what it says when a number is not there."""
import pandas as pd

from waznoun import i18n, schema, status


def _frame(extra_rows=()):
    rows = [
        {"date": "2025-01-06", "order_id": "o1", "customer": "A", "product": "Chair",
         "quantity": 1, "price": 100.0, "revenue": 100.0, "cost": 60.0, "profit": 40.0, "status": "completed"},
        {"date": "2025-01-07", "order_id": "o2", "customer": "B", "product": "Desk",
         "quantity": 1, "price": 50.0, "revenue": 50.0, "cost": 40.0, "profit": 10.0, "status": "completed"},
        {"date": "2025-01-08", "order_id": "o3", "customer": "A", "product": "Chair",
         "quantity": 1, "price": 100.0, "revenue": 100.0, "cost": 60.0, "profit": 40.0, "status": "completed"},
        {"date": "2025-01-09", "order_id": "o4", "customer": "C", "product": "Lamp",
         "quantity": 1, "price": 40.0, "revenue": 40.0, "cost": 60.0, "profit": -20.0, "status": "completed"},
    ] + list(extra_rows)
    return schema.standardize(pd.DataFrame(rows), schema.detect_mapping(pd.DataFrame(rows)))


def test_it_is_five_lines_and_the_numbers_are_the_ones_in_the_file():
    lines = status.status_lines(_frame(), "en", "EGP", issues=0)
    assert len(lines) == 5
    assert "290" in lines[0]            # 100 + 50 + 100 + 40
    assert "70" in lines[1]             # profit 40 + 10 + 40 - 20
    assert "4" in lines[2]              # four orders
    assert "Chair" in lines[3]
    assert "Lamp" not in lines[3]       # the best seller is the one that brings in the most


def test_the_comparison_line_only_appears_when_there_is_a_period_to_compare_with():
    frame = _frame()
    before = frame.copy()
    before["revenue"] = before["revenue"] / 2
    up = status.status_lines(frame, "en", "", prev=before, issues=0)[0]
    assert " Up " in up
    down = status.status_lines(before, "en", "", prev=frame, issues=0)[0]
    assert " Down " in down
    alone = status.status_lines(frame, "en", "", prev=None, issues=0)[0]
    assert i18n.tr("en", "st_vs_none").strip() in alone


def test_a_file_without_cost_says_profit_is_unknown_instead_of_printing_a_zero():
    frame = _frame()
    frame = frame.drop(columns=["cost", "profit"])
    lines = status.status_lines(frame, "en", "", issues=0)
    assert i18n.tr("en", "st_no_profit") in lines[1]


def test_products_that_lose_money_are_counted():
    lines = status.status_lines(_frame(), "en", "", issues=0)
    assert "Products losing money: 1" in lines[3]


def test_the_losing_products_line_reads_right_for_one_and_for_many():
    one = status.status_lines(_frame(), "en", "", issues=0)[3]
    assert "Products losing money: 1" in one
    extra = [{"date": "2025-01-10", "order_id": "o5", "customer": "B", "product": "Vase",
              "quantity": 1, "price": 20.0, "revenue": 20.0, "cost": 30.0, "profit": -10.0, "status": "completed"}]
    many = status.status_lines(_frame(extra), "en", "", issues=0)[3]
    assert "Products losing money: 2" in many


def test_a_cancelled_order_stays_out_of_revenue_like_the_cards_above_it():
    rows = [{"date": "2025-01-11", "order_id": "o9", "customer": "A", "product": "Chair",
             "quantity": 1, "price": 1000.0, "revenue": 1000.0, "cost": 500.0, "profit": 500.0,
             "status": "cancelled"}]
    lines = status.status_lines(_frame(rows), "en", "", issues=0)
    assert "290" in lines[0]            # the cancelled 1,000 is not revenue
    assert "70" in lines[1]


def test_an_order_with_several_lines_is_still_one_order():
    rows = [{"date": "2025-01-06", "order_id": "o1", "customer": "A", "product": "Desk",
             "quantity": 1, "price": 30.0, "revenue": 30.0, "cost": 10.0, "profit": 20.0,
             "status": "completed"}]
    lines = status.status_lines(_frame(rows), "en", "", issues=0)
    assert "Orders: 4" in lines[2]       # the extra line belongs to order o1


def test_a_previous_period_with_no_revenue_is_not_a_percentage():
    frame = _frame()
    before = frame.copy()
    before["revenue"] = 0.0
    line = status.status_lines(frame, "en", "", prev=before, issues=0)[0]
    assert i18n.tr("en", "st_vs_zero").strip() in line


def test_a_file_without_revenue_says_so_instead_of_printing_a_dash():
    frame = _frame().drop(columns=["revenue", "price"])
    lines = status.status_lines(frame, "en", "", issues=0)
    assert lines[0] == i18n.tr("en", "st_no_revenue")


def test_repeat_buyers_are_counted_by_order_not_by_row():
    """A second line item is not a second purchase: counting rows would call every buyer a repeat
    buyer and make the line say the opposite of the truth."""
    rows = [
        {"date": "2025-01-06", "order_id": "o1", "customer": "A", "product": "Chair",
         "quantity": 1, "price": 100.0, "revenue": 100.0, "cost": 60.0, "profit": 40.0, "status": "completed"},
        {"date": "2025-01-06", "order_id": "o1", "customer": "A", "product": "Desk",
         "quantity": 1, "price": 50.0, "revenue": 50.0, "cost": 30.0, "profit": 20.0, "status": "completed"},
        {"date": "2025-01-07", "order_id": "o2", "customer": "B", "product": "Lamp",
         "quantity": 1, "price": 40.0, "revenue": 40.0, "cost": 20.0, "profit": 20.0, "status": "completed"},
    ]
    frame = schema.standardize(pd.DataFrame(rows), schema.detect_mapping(pd.DataFrame(rows)))
    lines = status.status_lines(frame, "en", "", issues=0)
    assert "Orders: 2" in lines[2]
    assert "0.0%" in lines[4]           # nobody ordered twice, even though A has two rows


def test_customers_and_repeat_buyers():
    lines = status.status_lines(_frame(), "en", "", issues=0)
    assert "3" in lines[4]              # A, B, C
    assert "33" in lines[4]             # only A bought twice


def test_the_file_itself_is_mentioned_when_it_needs_cleaning():
    clean = status.status_lines(_frame(), "en", "", issues=0)[4]
    assert i18n.tr("en", "st_dq_clean").strip() in clean
    dirty = status.status_lines(_frame(), "en", "", issues=3)[4]
    assert "3" in dirty
    unknown = status.status_lines(_frame(), "en", "", issues=None)[4]
    assert i18n.tr("en", "st_dq_unknown").strip() in unknown   # nothing invented when nobody counted


def test_every_language_gives_five_readable_lines():
    frame = _frame()
    for lang in i18n.LANG_NAMES:
        lines = status.status_lines(frame, lang, "EGP", prev=frame, issues=2)
        assert len(lines) == 5, lang
        for line in lines:
            assert line.strip(), (lang, line)
            assert "nan" not in line.lower(), (lang, line)
            assert "{" not in line, (lang, line)      # no unfilled placeholder
            assert not line.startswith("st_"), (lang, line)   # no raw key


def test_the_message_is_numbered_so_it_reads_as_five_points():
    text = status.status_text(status.status_lines(_frame(), "ar", "EGP", issues=0))
    assert text.split("\n")[0].startswith("1. ")
    assert text.split("\n")[4].startswith("5. ")


def test_an_empty_frame_gives_no_lines():
    assert status.status_lines(pd.DataFrame(), "en") == []
