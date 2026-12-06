"""Arabic PDF: the brand must not come out reversed and a long name must stay inside its column."""
import re

import pytest


import pandas as pd
import pytest

from waznoun import reports

ARABIC_LONG = "جهاز تنقية هواء منزلي بمؤين بلازما وفلتر هيبا ثلاثي المراحل موديل إكس ٩٠٠ برو"


def test_mixed_keeps_the_latin_around_the_arabic_where_it_belongs():
    out = reports._mixed("The best product was " + ARABIC_LONG + ". 5.4% of orders were cancelled.")
    assert out.startswith("The best product was ")
    assert "5.4% of orders were cancelled." in out          # the Latin tail stays in its own order
    assert out.index("The best product") < out.index("5.4%")
    shaped = re.search(r"[\uFE70-\uFEFF]", out)      # presentation forms: the Arabic was shaped
    assert shaped is not None


def test_mixed_leaves_pure_latin_alone():
    assert reports._mixed("Plain English 12.5%") == "Plain English 12.5%"


def test_rtl_wrap_never_leaves_punctuation_alone_on_a_line():
    from reportlab.lib.styles import ParagraphStyle

    style = ParagraphStyle("t", fontName="DejaVu", fontSize=8.5, leading=11)
    wrapped = reports._rtl_wrap("إجمالي الإيرادات " + ARABIC_LONG + " .", style, 200)
    lines = wrapped.split("<br/>")
    assert all(line.strip() not in ("", ".", "،") for line in lines)


@pytest.mark.parametrize("lang", ["ar", "en"])
def test_long_product_name_pdf_builds_in_both_languages(frame, lang):
    long_frame = frame.copy()
    top = long_frame.groupby("product")["revenue"].sum().sort_values(ascending=False).index[0]
    long_frame.loc[long_frame["product"] == top, "product"] = ARABIC_LONG
    pdf = reports.build_pdf(long_frame, lang, "EGP", "شركة النور للتجارة والتوزيع")
    assert pdf[:4] == b"%PDF" and len(pdf) > 5000


def test_arabic_line_keeps_iso_dates_in_reading_order():
    """The bidi pass used to flip "2025-01-01" into "01-01-2025" inside an Arabic line."""
    out = reports._shape_ar("بين 2025-01-01 و2025-12-31")
    assert "2025-01-01" in out and "2025-12-31" in out
    assert "01-01-2025" not in out and "31-12-2025" not in out


def test_rtl_wrap_puts_the_bullet_at_the_start_of_the_line():
    from reportlab.lib.styles import ParagraphStyle

    style = ParagraphStyle("t", fontName="DejaVu", fontSize=8.5, leading=11)
    wrapped = reports._rtl_wrap("• ارتفاع مفاجئ في الإيرادات 2025-11-28: كانت 74,586 جنيه", style, 300)
    first = wrapped.split("<br/>")[0]
    assert first.endswith("•"), first            # display order is left to right, so the marker sits at the end
    assert "2025-11-28" in wrapped


def _small_frame():
    import pandas as pd
    from waznoun import schema
    rows = [dict(order_id=f"o{i}", date="2025-01-05", product="A", quantity=2, price=100, cost=60,
                 status="Completed", customer=f"c{i%4}", revenue=200, profit=80) for i in range(12)]
    rows.append(dict(order_id="r1", date="2025-01-06", product="A", quantity=1, price=100, cost=60,
                     status="Returned", customer="c1", revenue=100, profit=40))
    df = pd.DataFrame(rows)
    return schema.standardize(df, schema.detect_mapping(df))


def test_the_note_keeps_its_words_and_escapes_what_would_break_the_pdf():
    """A file name with & or < in it must not take the export down, and the sentence must survive."""
    from reportlab.lib.styles import ParagraphStyle
    from waznoun import brief
    st = ParagraphStyle("w", fontName="DejaVu", fontSize=8.5, leading=12)
    got = brief.note_paragraph("2 rows & <sales>.xlsx", st, False, 400).getPlainText()
    assert "2 rows & <sales>.xlsx" in got
    # the right-to-left path hands ReportLab shaped glyphs, so the words come back in presentation form;
    # what matters is that the digits and the escaped file name survive and nothing is dropped
    shaped = brief.note_paragraph("2 صف متعلّم & <sales>", st, True, 400).getPlainText()
    assert "2" in shaped and "<sales>" in shaped and len(shaped) >= 20


def test_the_decisions_page_stays_one_page_with_a_long_note():
    """The page is called one page: a long data-quality line must not push the last item onto a second."""
    import re as _re
    from waznoun import brief
    df = _small_frame()
    note = " · ".join([f"row {i} was counted as money back" for i in range(12)])
    for lang in ("ar", "en"):
        pdf = brief.build_decisions(df, lang, "", None, excluded=note)
        pages = len(_re.findall(rb"/Type\s*/Page[^s]", pdf))
        assert pages == 1, (lang, pages)
