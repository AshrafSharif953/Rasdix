"""Report generation: PDF (ReportLab), Excel (OpenPyXL) and CSV.

Arabic text is shaped with arabic-reshaper and python-bidi when available and uses the bundled Cairo font.
Spreadsheet exports neutralize anything that could run as a formula.
"""
from __future__ import annotations

import io
import re
from pathlib import Path

import numpy as np
import pandas as pd

from . import anomaly as anom
from . import customers as cust
from . import forecast as fc
from . import i18n
from . import insights
from . import metrics as mt
from . import products as prod
from .loader import neutralize_formulas

FONT_DIR = Path(__file__).resolve().parents[1] / "assets" / "fonts"


def mask_customers(df: pd.DataFrame) -> pd.DataFrame:
    """Replace customer identifiers with C-1, C-2... (stable within the file)."""
    if "customer" not in df:
        return df
    out = df.copy()
    codes = {v: f"C-{i + 1}" for i, v in enumerate(out["customer"].dropna().unique())}
    out["customer"] = out["customer"].map(codes).astype("string")
    return out


def _collect(df: pd.DataFrame, lang: str, currency: str, mask: bool) -> dict:
    d = mask_customers(df) if mask else df
    k = mt.kpis(d)
    ptab = prod.product_table(d)
    ctab = cust.customer_table(d)
    res = fc.forecast_revenue(d)
    return {
        "df": d, "kpis": k, "products": ptab, "customers": ctab,
        "cities": cust.city_table(d), "payments": mt.by_dimension(d, "payment"), "categories": mt.by_dimension(d, "category"),
        "monthly": mt.time_series(d, "MS", "revenue"), "monthly_profit": mt.time_series(d, "MS", "profit") if "profit" in d else pd.DataFrame(),
        "anomalies": anom.detect_all(d)[:12], "recs": insights.recommendations(d), "forecast": res,
        "review": prod.products_to_review(d), "rfm": cust.rfm(d),
        # no cost column at all is coverage zero, not "unknown": profit would be counted at zero cost
        "cost_cov": (float(d["cost"].notna().mean()) if "cost" in d else 0.0) if len(d) else None,
    }


def _exec_summary(lang: str, c: dict, currency: str) -> str:
    k = c["kpis"]
    df = c["df"]
    start = df["date"].min().strftime("%Y-%m-%d") if "date" in df and df["date"].notna().any() else "?"
    end = df["date"].max().strftime("%Y-%m-%d") if "date" in df and df["date"].notna().any() else "?"
    top = str(c["products"].iloc[0]["product"]) if not c["products"].empty else "-"
    profit = ""
    if not np.isnan(k["profit"]):
        profit = i18n.tr(lang, "rep_exec_profit", profit=i18n.fmt_money(k["profit"], currency), margin=k["margin"])
    cancel = "" if np.isnan(k["cancel_rate"]) else i18n.tr(lang, "rep_exec_cancel", rate=k["cancel_rate"])
    return i18n.tr(lang, "rep_exec_text", start=start, end=end, rev=i18n.fmt_money(k["revenue"], currency), orders=i18n.fmt_num(k["orders"]),
                   aov=i18n.fmt_money(k["aov"], currency), profit=profit, top=top, cancel=cancel)


# ------------------------------------------------------------------ PDF
_LTR_RUN = re.compile("([A-Za-z0-9\u2212][A-Za-z0-9\u2212\\-_:.,/%+]*)")
_LRE, _PDF = "\u202a", "\u202c"


def _protect_ltr(text: str) -> str:
    """A date or a number inside an Arabic line must not be reordered by the bidi pass.

    The bidi algorithm treats "2025-01-01" as digits and separators in a right-to-left line and can flip the
    groups, so the PDF showed dates backwards. Wrapping each Latin/number run in an LRE ... PDF embedding pins
    it left-to-right, which is how the same text already looks in the app.
    """
    return _LTR_RUN.sub(lambda m: _LRE + m.group(1) + _PDF, text)


def _shape_ar(text: str) -> str:
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display
        _t = str(text)
        for _c in ("\u2066", "\u2067", "\u2068", "\u2069"):
            _t = _t.replace(_c, "")
        out = get_display(arabic_reshaper.reshape(_protect_ltr(_t)))
        return out.replace(_LRE, "").replace(_PDF, "")
    except Exception:
        return str(text)


_AR_CHARS = re.compile(r"[\u0600-\u06FF]")


def _mixed(text: str) -> str:
    """Latin text that carries an Arabic name: shape each Arabic island on its own, keep everything else as it is.

    Running the bidi algorithm over the whole paragraph would move the Latin parts around the Arabic one, so the
    paragraph stays in logical order and only the Arabic runs are turned into their display form.
    """
    s = str(text)
    if not _AR_CHARS.search(s):
        return s
    out: list[str] = []
    run: list[str] = []
    for tok in s.split(" "):
        if _AR_CHARS.search(tok):
            run.append(tok)
            continue
        if run:
            out.append(_shape_ar(" ".join(run)))
            run = []
        out.append(tok)
    if run:
        out.append(_shape_ar(" ".join(run)))
    return " ".join(out)


def register_fonts() -> None:
    """Make the Arabic-capable font available. Idempotent on purpose.

    Every builder used to register it inline, so a helper that measured or wrapped text before any
    builder had run raised a KeyError from the font registry - a real crash that only showed up when a
    test called the helper on its own. One function, called by the builders and by the text helpers.
    """
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    if "DejaVu" in pdfmetrics.getRegisteredFontNames():
        return
    pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
    pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))


def _rtl_wrap(text: str, style, width: float) -> str:
    """Greedy word wrap in logical order, then shape each line on its own so line order stays correct."""
    from reportlab.pdfbase.pdfmetrics import stringWidth
    from xml.sax.saxutils import escape
    register_fonts()
    s = str(text)
    bullet = ""
    if s.startswith("• "):
        bullet, s = "•", s[2:]
    lines: list[str] = []
    cur = ""
    for w in s.split(" "):
        cand = (cur + " " + w).strip()
        if cur and stringWidth(_shape_ar(cand), style.fontName, style.fontSize) > width - 4:
            lines.append(cur)
            cur = w
        else:
            cur = cand
    if cur:
        lines.append(cur)
    # a lone "." or "،" must not sit on a line of its own
    merged: list[str] = []
    for line in lines:
        if merged and not re.search(r"[^\W\d_]", line, re.UNICODE):
            merged[-1] = merged[-1] + line
        else:
            merged.append(line)
    shaped = [escape(_shape_ar(line)) for line in merged]
    if bullet and shaped:
        shaped[0] = shaped[0] + " " + bullet   # display order runs left to right, so the marker goes at the end
    return "<br/>".join(shaped)


def build_pdf(df: pd.DataFrame, lang: str = "en", currency: str = "", business: str = "", mask: bool = False, period: str = "",
              excluded: str = "") -> bytes:
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.lineplots import LinePlot
    from reportlab.graphics.shapes import Drawing, String
    from reportlab.lib import colors
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.units import cm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.platypus import PageBreak, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

    rtl = lang == "ar"
    font = "Helvetica"
    bold = "Helvetica-Bold"
    try:
        # DejaVu Sans covers Arabic presentation forms and Latin, so one font works for both languages
        if "DejaVu" not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont("DejaVu", str(FONT_DIR / "DejaVuSans.ttf")))
            pdfmetrics.registerFont(TTFont("DejaVu-Bold", str(FONT_DIR / "DejaVuSans-Bold.ttf")))
        font, bold = "DejaVu", "DejaVu-Bold"
    except Exception:
        pass
    shape = lambda s: s
    if rtl:
        try:
            import arabic_reshaper
            from bidi.algorithm import get_display
            shape = lambda s: get_display(arabic_reshaper.reshape(str(s).replace("\u2067", "").replace("\u2069", "").replace("\u2068", "").replace("\u2066", "")))
        except Exception:
            pass
    T = lambda key, **kw: shape(i18n.tr(lang, key, **kw))
    from xml.sax.saxutils import escape as _esc
    from reportlab.platypus import Paragraph as _Paragraph

    def Paragraph(text, style):  # noqa: N802 - wraps reportlab's, same call shape
        """RTL text must be wrapped in logical order and shaped per line, or lines come out reversed."""
        if not rtl:
            return _Paragraph(_esc(_mixed(text)), style)
        return _Paragraph(_rtl_wrap(text, style, W), style)
    M = lambda v: i18n.fmt_money(v, currency)
    NAVY, BLUE = colors.HexColor("#0B1F3A"), colors.HexColor("#2F80ED")
    align = 2 if rtl else 0
    st_h1 = ParagraphStyle("h1", fontName=bold, fontSize=22, textColor=NAVY, alignment=align, spaceAfter=4, leading=28)
    st_h2 = ParagraphStyle("h2", fontName=bold, fontSize=14, textColor=BLUE, alignment=align, spaceBefore=12, spaceAfter=6, leading=20)
    st_p = ParagraphStyle("p", fontName=font, fontSize=10.5, textColor=colors.HexColor("#1D2B44"), alignment=align, leading=16)
    st_small = ParagraphStyle("s", fontName=font, fontSize=8.5, textColor=colors.HexColor("#5B6B85"), alignment=align, leading=12)
    st_warn = ParagraphStyle("w", fontName=bold, fontSize=9, textColor=colors.HexColor("#B3261E"), alignment=align, leading=13, spaceBefore=6)

    W = A4[0] - 3.6 * cm
    c = _collect(df, lang, currency, mask)
    k = c["kpis"]
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=1.8 * cm, rightMargin=1.8 * cm, topMargin=1.6 * cm, bottomMargin=1.6 * cm,
                            title=i18n.tr(lang, "rep_title"), author="Waznoun | وَزْنون")
    story = []
    story.append(Paragraph((business or "Waznoun | وَزْنون"), st_small))
    story.append(Paragraph(i18n.tr(lang, "rep_title"), st_h1))
    start = df["date"].min().strftime("%Y-%m-%d") if "date" in df and df["date"].notna().any() else ""
    end = df["date"].max().strftime("%Y-%m-%d") if "date" in df and df["date"].notna().any() else ""
    story.append(Paragraph((f"{i18n.tr(lang, 'rep_period')}: {period or (start + ' - ' + end)}"), st_small))
    if excluded:                      # never let a dropped row look like a row that was counted
        story.append(Paragraph(excluded, st_warn))
    if c.get("cost_cov") is not None and c["cost_cov"] < 0.999:
        story.append(Paragraph(T("rep_cost_cov", pct=f"{c['cost_cov'] * 100:.0f}"), st_warn))
    story.append(Spacer(1, 8))

    st_cell = ParagraphStyle("cell", fontName=font, fontSize=8.5, textColor=colors.HexColor("#1D2B44"), alignment=align, leading=11)
    st_head = ParagraphStyle("head", fontName=bold, fontSize=8.5, textColor=colors.white, alignment=align, leading=11)

    def _cell(text, width, head=False):
        """A cell is a paragraph, so a long name wraps inside its column instead of running over the next one."""
        s = "" if text is None else str(text)
        if head:
            return _Paragraph(_esc(s), st_head)
        if rtl:
            return _Paragraph(_rtl_wrap(s, st_cell, max(width - 10, 20)), st_cell)
        return _Paragraph(_esc(_mixed(s)), st_cell)

    def table(rows, widths=None, header=True):
        if rtl:
            rows = [list(reversed(r)) for r in rows]
            if widths:
                widths = list(reversed(widths))
        ncol = max(len(r) for r in rows) if rows else 1
        widths = widths or [W / ncol] * ncol
        rows = [[_cell(c, widths[j] if j < len(widths) else W / ncol, head=(i == 0 and header)) for j, c in enumerate(r)]
                for i, r in enumerate(rows)]
        t = Table(rows, colWidths=widths, repeatRows=1 if header else 0)
        style = [("FONTNAME", (0, 0), (-1, -1), font), ("FONTSIZE", (0, 0), (-1, -1), 9), ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#D5DDEA")),
                 ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F5F8FC")]),
                 ("ALIGN", (0, 0), (-1, -1), "RIGHT" if rtl else "LEFT"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]
        if header:
            style += [("BACKGROUND", (0, 0), (-1, 0), NAVY), ("TEXTCOLOR", (0, 0), (-1, 0), colors.white), ("FONTNAME", (0, 0), (-1, 0), bold)]
        t.setStyle(TableStyle(style))
        return t

    # executive summary
    story.append(Paragraph(i18n.tr(lang, "rep_exec"), st_h2))
    story.append(Paragraph((_exec_summary(lang, c, currency)), st_p))

    # KPIs
    story.append(Paragraph(i18n.tr(lang, "rep_kpis"), st_h2))
    K = lambda key: i18n.tr(lang, key)
    kp = [[T("c_name"), T("c_value")],
          [K("k_revenue"), M(k["revenue"])], [K("k_profit"), M(k["profit"])], [K("k_orders"), i18n.fmt_num(k["orders"])],
          [K("k_aov"), M(k["aov"])], [K("k_margin"), i18n.fmt_pct(k["margin"], lang=lang)],
          [K("k_customers"), i18n.fmt_num(k["customers"]) if k["customers"] is not None else "-"], [K("k_cancel"), i18n.fmt_pct(k["cancel_rate"], lang=lang)]]
    story.append(table(kp, [W * 0.55, W * 0.45]))

    # monthly revenue chart
    m = c["monthly"]
    if len(m) >= 2:
        story.append(Paragraph(i18n.tr(lang, "rep_sales"), st_h2))
        d = Drawing(W, 170)
        bc = VerticalBarChart()
        bc.x, bc.y, bc.width, bc.height = 40, 30, W - 60, 120
        vals = [float(v) for v in m["revenue"].tolist()]
        bc.data = [vals[::-1] if rtl else vals]
        labels = [p.strftime("%y-%m") for p in m["period"]]
        bc.categoryAxis.categoryNames = labels[::-1] if rtl else labels
        bc.categoryAxis.labels.fontName = font
        bc.categoryAxis.labels.fontSize = 7
        bc.valueAxis.labels.fontName = font
        bc.valueAxis.labels.fontSize = 7
        bc.valueAxis.valueMin = 0
        bc.bars[0].fillColor = BLUE
        bc.bars[0].strokeColor = None
        bc.barWidth = 8
        d.add(bc)
        d.add(String(40, 156, shape(i18n.tr(lang, "chart_revenue_trend")), fontName=bold, fontSize=9, fillColor=NAVY))
        story.append(d)

    # profit analysis
    pt = c["products"]
    if not pt.empty and "profit" in pt:
        story.append(Paragraph(i18n.tr(lang, "rep_profit"), st_h2))
        worst = pt.sort_values("profit").head(5)
        rows = [[T("c_product"), T("c_revenue"), T("c_profit"), T("c_margin")]]
        for _, r in worst.iterrows():
            rows.append([str(r["product"]), M(r["revenue"]), M(r["profit"]), i18n.fmt_pct(r["margin_pct"], lang=lang)])
        story.append(table(rows, [W * 0.34, W * 0.22, W * 0.22, W * 0.22]))

    # top products
    if not pt.empty:
        story.append(Paragraph(i18n.tr(lang, "rep_products"), st_h2))
        rows = [[T("c_product"), T("c_revenue"), T("c_orders")] + ([T("c_profit")] if "profit" in pt else [])]
        for _, r in pt.head(8).iterrows():
            rows.append([str(r["product"]), M(r["revenue"]), i18n.fmt_num(r["orders"])] + ([M(r["profit"])] if "profit" in pt else []))
        w = [W * 0.34, W * 0.22, W * 0.2] + ([W * 0.24] if "profit" in pt else [])
        story.append(table(rows, w))

    # customers
    ct = c["customers"]
    if not ct.empty:
        story.append(Paragraph(i18n.tr(lang, "rep_customers"), st_h2))
        rs = cust.repeat_summary(ct)
        story.append(Paragraph((f"{i18n.tr(lang, 'cust_total')}: {rs['customers']:,}  |  {i18n.tr(lang, 'cust_repeat_rate')}: {rs['repeat_rate']:.0f}%  |  "
                                     f"{i18n.tr(lang, 'cust_avg')}: {M(rs['avg_spend'])}  |  {i18n.tr(lang, 'cust_top10')}: {rs['top10_share']:.0f}%"), st_p))
        rows = [[T("c_customer"), T("c_orders"), T("c_revenue")]]
        for _, r in ct.head(8).iterrows():
            rows.append([str(r["customer"]), i18n.fmt_num(r["orders"]), M(r["revenue"])])
        story.append(Spacer(1, 6))
        story.append(table(rows, [W * 0.4, W * 0.25, W * 0.35]))

    # anomalies
    story.append(Paragraph(i18n.tr(lang, "rep_anomalies"), st_h2))
    if c["anomalies"]:
        for a in c["anomalies"][:8]:
            title, why = i18n.render_anomaly(lang, a, currency)
            when = a.when.strftime("%Y-%m-%d") if a.when is not None else ""
            story.append(Paragraph((f"• {title} {when}: {why}"), st_p))
    else:
        story.append(Paragraph(i18n.tr(lang, "no_anomalies"), st_p))

    # forecast
    res = c["forecast"]
    if res is not None and not res.forecast.empty:
        story.append(Paragraph(i18n.tr(lang, "rep_forecast"), st_h2))
        f = res.forecast
        story.append(Paragraph((i18n.tr(lang, "fc_total", n=len(f), unit=i18n.tr(lang, f"fc_freq_{res.freq}"), mid=M(f["forecast"].sum()),
                                             lo=M(f["lower"].sum()), hi=M(f["upper"].sum()))), st_p))
        if res.mape is not None:
            story.append(Paragraph((i18n.tr(lang, "fc_accuracy", mape=res.mape)), st_small))

    # recommendations
    story.append(Paragraph(i18n.tr(lang, "rep_recs"), st_h2))
    for r in c["recs"]:
        story.append(Paragraph(("• " + i18n.render_recommendation(lang, r, currency)), st_p))
        story.append(Spacer(1, 3))
    story.append(Spacer(1, 14))
    story.append(Paragraph(i18n.tr(lang, "rep_note"), st_small))
    story.append(Paragraph(i18n.tr(lang, "rep_generated"), st_small))

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont(font, 8)
        canvas.setFillColor(colors.HexColor("#5B6B85"))
        canvas.drawCentredString(A4[0] / 2, 0.9 * cm, _shape_ar(f"Waznoun | وَزْنون  |  {doc_.page}"))
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()


# ------------------------------------------------------------------ Excel
def build_excel(df: pd.DataFrame, lang: str = "en", currency: str = "", mask: bool = False, excluded: str = "") -> bytes:
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    c = _collect(df, lang, currency, mask)
    k = c["kpis"]
    T = lambda key: i18n.tr(lang, key)
    sheets: dict[str, pd.DataFrame] = {}
    sheets[T("rep_kpis")[:31]] = pd.DataFrame({
        T("c_name"): [T("k_revenue"), T("k_profit"), T("k_orders"), T("k_aov"), T("k_margin"), T("k_customers"), T("k_cancel")],
        T("c_value"): [k["revenue"], k["profit"], k["orders"], k["aov"], k["margin"], k["customers"], k["cancel_rate"]]})
    if excluded:                      # the workbook says which rows are not in it
        _kpi = sheets[T("rep_kpis")[:31]]
        _kpi.loc[len(_kpi)] = [T("rep_excluded_label"), excluded]
    if c.get("cost_cov") is not None and c["cost_cov"] < 0.999:
        _kpi = sheets[T("rep_kpis")[:31]]
        _kpi.loc[len(_kpi)] = [T("rep_cost_cov_label"), i18n.tr(lang, "rep_cost_cov", pct=f"{c['cost_cov'] * 100:.0f}")]
    m = c["monthly"]
    if not m.empty:
        sheets[T("rep_sales")[:31]] = m.rename(columns={"period": T("c_month"), "revenue": T("c_revenue")}).assign(**{T("c_month"): m["period"].dt.strftime("%Y-%m")})
    colmap = {"product": T("c_product"), "revenue": T("c_revenue"), "profit": T("c_profit"), "orders": T("c_orders"), "quantity": T("c_quantity"),
              "margin_pct": T("c_margin"), "avg_price": T("c_avg_price"), "avg_unit_cost": T("c_avg_cost"), "city": T("c_city"), "customers": T("c_customers"),
              "customer": T("c_customer"), "avg_order": T("c_avg_order"), "category": T("c_category"), "payment": T("f_payment")}
    if not c["products"].empty:
        sheets[T("rep_products")[:31]] = c["products"].rename(columns=colmap)
    if not c["customers"].empty:
        sheets[T("rep_customers")[:31]] = c["customers"].head(500).rename(columns=colmap)
    if not c["rfm"].empty:
        sheets["RFM"] = c["rfm"].head(500).rename(columns=colmap)
    if not c["cities"].empty:
        sheets[T("c_city")[:31]] = c["cities"].rename(columns=colmap)
    if not c["review"].empty:
        sheets[T("rep_recs")[:31] + " (products)"[:0]] = c["review"].assign(reason=c["review"]["reason"].map(lambda r: T("reason_" + r))).rename(columns={"product": T("c_product"), "reason": T("c_reason"), "value": T("c_value")})
    if c["anomalies"]:
        rows = []
        for a in c["anomalies"]:
            title, why = i18n.render_anomaly(lang, a, currency)
            rows.append({T("c_when"): a.when.strftime("%Y-%m-%d") if a.when is not None else "", T("c_kind"): title, T("c_severity"): T("sev_" + a.severity), T("why_flagged"): why})
        sheets[T("rep_anomalies")[:31]] = pd.DataFrame(rows)
    res = c["forecast"]
    if res is not None and not res.forecast.empty:
        f = res.forecast.copy()
        f["period"] = f["period"].dt.strftime("%Y-%m-%d")
        sheets[T("rep_forecast")[:31]] = f.rename(columns={"period": T("c_period"), "forecast": T("c_forecast"), "lower": T("c_lower"), "upper": T("c_upper")})
    sheets[T("rep_recs")[:31]] = pd.DataFrame({T("rep_recs"): [i18n.render_recommendation(lang, r, currency) for r in c["recs"]]})

    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        used = set()
        for name, frame in sheets.items():
            nm = "".join(ch for ch in name if ch not in "[]:*?/\\")[:31] or "Sheet"
            while nm in used:
                nm = nm[:28] + "_" + str(len(used))
            used.add(nm)
            neutralize_formulas(frame).to_excel(xw, sheet_name=nm, index=False)
            ws = xw.sheets[nm]
            ws.sheet_view.rightToLeft = lang == "ar"
            for cell in ws[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="0B1F3A")
                cell.alignment = Alignment(horizontal="center")
            for i, col in enumerate(frame.columns, 1):
                width = max([len(str(col))] + [len(str(v)) for v in frame[col].head(200)]) + 3
                ws.column_dimensions[get_column_letter(i)].width = min(max(width, 10), 70)
            ws.freeze_panes = "A2"
    return buf.getvalue()


def build_data_excel(df: pd.DataFrame, changes: list[dict] | None = None, lang: str = "en") -> bytes:
    """The cleaned file itself, plus a sheet that says exactly what was changed and how many rows it touched."""
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    T = lambda key: i18n.tr(lang, key)
    data = neutralize_formulas(df.drop(columns=[c for c in ("month",) if c in df.columns]))
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        sheet = T("clean_data_sheet")[:31] or "Data"
        data.to_excel(xw, sheet_name=sheet, index=False)
        ws = xw.sheets[sheet]
        ws.sheet_view.rightToLeft = lang == "ar"
        for cell in ws[1]:
            cell.font = Font(bold=True, color="FFFFFF")
            cell.fill = PatternFill("solid", fgColor="0B1F3A")
            cell.alignment = Alignment(horizontal="center")
        for i, col in enumerate(data.columns, 1):
            width = max([len(str(col))] + [len(str(v)) for v in data[col].head(200)]) + 3
            ws.column_dimensions[get_column_letter(i)].width = min(max(width, 10), 70)
        ws.freeze_panes = "A2"
        if changes:
            ch = pd.DataFrame(changes)
            name = T("clean_changes_sheet")[:31] or "Changes"
            ch.to_excel(xw, sheet_name=name, index=False)
            wc = xw.sheets[name]
            wc.sheet_view.rightToLeft = lang == "ar"
            for cell in wc[1]:
                cell.font = Font(bold=True, color="FFFFFF")
                cell.fill = PatternFill("solid", fgColor="0B1F3A")
                cell.alignment = Alignment(horizontal="center")
            for i, col in enumerate(ch.columns, 1):
                width = max([len(str(col))] + [len(str(v)) for v in ch[col].head(200)]) + 3
                wc.column_dimensions[get_column_letter(i)].width = min(max(width, 10), 70)
    return buf.getvalue()


def build_changes_csv(changes: list[dict], lang: str = "en") -> bytes:
    """The change log on its own, for anyone who wants a record next to the cleaned file."""
    return pd.DataFrame(changes or []).to_csv(index=False).encode("utf-8-sig")


def build_csv(df: pd.DataFrame, mask: bool = False) -> bytes:
    d = mask_customers(df) if mask else df
    out = d.drop(columns=[c for c in ("month",) if c in d.columns])
    return neutralize_formulas(out).to_csv(index=False).encode("utf-8-sig")
