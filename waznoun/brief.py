"""One-page executive brief (PDF): health score, four numbers, three actions, losing products, next-period outlook."""
from __future__ import annotations

import io

import pandas as pd

from . import forecast as fc
from . import health, i18n, insights, metrics as mt, products as prod
from .reports import FONT_DIR, _rtl_wrap, _shape_ar, register_fonts


_MARKS = (0x2066, 0x2067, 0x2068, 0x2069, 0x200e, 0x200f)


def note_paragraph(text: str, style, rtl: bool, width: float):
    """The data-quality line as a paragraph. Escaped on both paths, so a file name with & or < cannot
    break the whole export, and shaped when the page runs right to left."""
    from reportlab.platypus import Paragraph as _P
    from xml.sax.saxutils import escape
    clean_text = str(text).translate({c: None for c in _MARKS})
    return _P(_rtl_wrap(clean_text, style, width) if rtl else escape(clean_text), style)


def build_brief(df: pd.DataFrame, lang: str = "ar", currency: str = "", business: str = "",
                excluded: str = "") -> bytes:
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph as P, SimpleDocTemplate, Spacer, Table, TableStyle
    from xml.sax.saxutils import escape

    rtl = lang == "ar"
    font, bold = "Helvetica", "Helvetica-Bold"
    try:
        register_fonts()
        font, bold = "DejaVu", "DejaVu-Bold"
    except Exception:
        pass
    W = A4[0] - 3.6 * cm
    NAVY, BLUE = colors.HexColor("#0B1F3A"), colors.HexColor("#2F80ED")
    al = 2 if rtl else 0
    h1 = ParagraphStyle("h1", fontName=bold, fontSize=20, textColor=NAVY, alignment=al, leading=26)
    h2 = ParagraphStyle("h2", fontName=bold, fontSize=12.5, textColor=BLUE, alignment=al, spaceBefore=10, spaceAfter=4, leading=18)
    pp = ParagraphStyle("p", fontName=font, fontSize=10, textColor=colors.HexColor("#1D2B44"), alignment=al, leading=15)
    sm = ParagraphStyle("s", fontName=font, fontSize=8, textColor=colors.HexColor("#5B6B85"), alignment=al, leading=11)
    kv = ParagraphStyle("k", fontName=bold, fontSize=15, textColor=NAVY, alignment=1, leading=20)
    warn = ParagraphStyle("w", fontName=font, fontSize=8.5, textColor=colors.HexColor("#B3261E"), alignment=al, leading=12)
    kl = ParagraphStyle("kl", fontName=font, fontSize=8, textColor=colors.HexColor("#5B6B85"), alignment=1, leading=11)

    def clean(text):
        return str(text).translate({c: None for c in (0x2066, 0x2067, 0x2068, 0x2069, 0x200e, 0x200f)})

    def para(text, style):
        text = clean(text)
        return P(_rtl_wrap(text, style, W) if rtl else escape(str(text)), style)

    def cell(text, style):
        text = clean(text)
        return P(escape(_shape_ar(text)) if rtl else escape(str(text)), style)

    T = lambda k, **kw: i18n.tr(lang, k, **kw)
    M = lambda v: i18n.fmt_money(v, currency, lang)
    k = mt.kpis(df)
    h = health.health_score(df)
    story = [para(business or T("app_name"), h1), para(T("brief_sub"), sm)]
    if excluded:                      # the same line the full report carries: no number changed without a word
        story.append(note_paragraph(excluded, warn, rtl, W))
    story.append(Spacer(1, 8))
    if h["score"] is not None:
        story += [para(T("health_title"), h2), para(f"{h['score']} / 100  -  {T('h_' + h['level'])}", pp)]
    ts = mt.time_series(df, "MS", "revenue", trim=True)
    g = mt.growth(float(ts["revenue"].iloc[-1]), float(ts["revenue"].iloc[-2])) if len(ts) >= 2 else float("nan")
    items = [(T("k_revenue"), M(k["revenue"])), (T("k_profit"), M(k["profit"])), (T("k_orders"), f"{k['orders']:,.0f}"),
             (T("k_growth"), i18n.fmt_pct(g, lang=lang) if g == g else "-")]
    if rtl:
        items = items[::-1]
    tbl = Table([[cell(v, kv) for _, v in items], [cell(l, kl) for l, _ in items]], colWidths=[W / 4] * 4)
    tbl.setStyle(TableStyle([("BOX", (0, 0), (-1, -1), 0.6, colors.HexColor("#D5DDEB")), ("INNERGRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#E2E8F2")),
                             ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story += [Spacer(1, 8), tbl, para(T("today_title"), h2)]
    for r in insights.recommendations(df, 12)[:3]:
        story.append(para("• " + i18n.render_recommendation(lang, r, currency), pp))
        story.append(Spacer(1, 3))
    pa = health.product_actions(df)
    if not pa.empty:
        story.append(para(T("brief_review"), h2))
        for _, row in pa.head(4).iterrows():
            story.append(para(f"• {row['product']}: {T(row['action'])}" if "action" in row else f"• {row['product']}", pp))
    res = fc.forecast_revenue(df)
    if res is not None and not res.forecast.empty:
        story.append(para(T("brief_outlook"), h2))
        story.append(para(T("fc_total", n=len(res.forecast), unit=T(f"fc_freq_{res.freq}"), mid=M(res.forecast["forecast"].sum()),
                            lo=M(res.forecast["lower"].sum()), hi=M(res.forecast["upper"].sum())), pp))
    story += [Spacer(1, 10), para(T("brief_note"), sm)]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.4 * cm,
                      title=T("brief_title"), author="Waznoun").build(story)
    return buf.getvalue()


def build_decisions(df: pd.DataFrame, lang: str = "ar", currency: str = "", raw: pd.DataFrame | None = None,
                    excluded: str = "") -> bytes:
    """One page: the five things to look at first, ranked by the money at stake."""
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import Paragraph as P, SimpleDocTemplate, Spacer
    from xml.sax.saxutils import escape

    from . import decisions as dec

    rtl = lang == "ar"
    font, bold = "Helvetica", "Helvetica-Bold"
    try:
        register_fonts()
        font, bold = "DejaVu", "DejaVu-Bold"
    except Exception:
        pass
    W = A4[0] - 3.6 * cm
    al = 2 if rtl else 0
    NAVY = colors.HexColor("#0B1F3A")
    h1 = ParagraphStyle("h1", fontName=bold, fontSize=19, textColor=NAVY, alignment=al, leading=25)
    pp = ParagraphStyle("p", fontName=font, fontSize=10.5, textColor=colors.HexColor("#1D2B44"), alignment=al, leading=16)
    sm = ParagraphStyle("s", fontName=font, fontSize=8, textColor=colors.HexColor("#5B6B85"), alignment=al, leading=11)
    warn = ParagraphStyle("w", fontName=font, fontSize=8.5, textColor=colors.HexColor("#B3261E"), alignment=al, leading=12)
    T = lambda k, **kw: i18n.tr(lang, k, **kw)

    def clean(text):
        return str(text).translate({c: None for c in (0x2066, 0x2067, 0x2068, 0x2069, 0x200e, 0x200f)})

    def para(text, style):
        text = clean(text)
        return P(_rtl_wrap(text, style, W) if rtl else escape(str(text)), style)

    brand = T("app_name") if rtl else "Waznoun"
    story = [para(T("dec_title"), h1), para(brand + "  -  " + T("dec_sub"), sm)]
    if excluded:                      # the same line the full report carries
        story.append(note_paragraph(excluded, warn, rtl, W))
    story.append(Spacer(1, 12))
    items = dec.rank(df, raw, 5)
    if not items:
        story.append(para(T("dec_empty"), pp))
    for i, it in enumerate(items, 1):
        story.append(para(f"{i}. " + i18n.render_decision(lang, it, currency), pp))
        story.append(Spacer(1, 6))
    story += [Spacer(1, 12), para(T("tpl_generic_note"), sm)]
    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.4 * cm,
                      title=T("dec_pdf"), author="Waznoun").build(story)
    return buf.getvalue()
