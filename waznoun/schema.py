"""Column detection: map a user's raw columns onto the canonical sales schema."""
from __future__ import annotations

import re
import numpy as np
import pandas as pd

CANONICAL = [
    "date", "time", "order_id", "product", "category", "quantity", "price",
    "revenue", "cost", "profit", "customer", "city", "payment", "status", "currency",
    # optional: a company export often carries these, and every one of them unlocks an analysis.
    # None of them is required: a file without them is analysed exactly as before.
    "discount", "channel", "salesperson", "branch", "supplier", "stock",
]
REQUIRED_ANY = ["date", "revenue"]  # revenue can be derived from quantity*price

ALIASES = {
    "date": ["date", "order date", "orderdate", "order_date", "sale date", "created at", "created_at", "day",
             "التاريخ", "تاريخ", "تاريخ الطلب", "تاريخ البيع"],
    "time": ["order time", "order_time", "ordertime", "time of order", "transaction time", "checkout time", "time", "hour",
             "timestamp", "datetime", "date time",
             "وقت الطلب", "وقت", "الوقت", "الساعة", "ساعة الطلب", "التوقيت",
             "heure", "hora", "saat", "ساعت"],
    "order_id": ["order id", "orderid", "order_id", "order no", "order number", "invoice", "invoice no", "id", "transaction id",
                 "رقم الطلب", "رقم الفاتورة", "الفاتورة", "الطلب"],
    "product": ["product", "product name", "item", "item name", "sku", "المنتج", "اسم المنتج", "المنتجات", "الصنف", "صنف"],
    "category": ["category", "product category", "type", "department", "الفئة", "التصنيف", "القسم", "فئة"],
    "quantity": ["quantity", "qty", "units", "count", "amount sold", "الكمية", "كمية", "العدد"],
    "price": ["price", "unit price", "unit_price", "selling price", "sale price", "سعر البيع", "السعر", "سعر الوحدة"],
    "revenue": ["revenue", "sales", "total", "total price", "total sales", "amount", "order total", "line total",
                "الإيرادات", "المبيعات", "الإجمالي", "اجمالي", "إجمالي المبيعات", "المبلغ", "الاجمالي"],
    "cost": ["cost", "total cost", "cogs", "unit cost", "unit_cost", "product cost", "buying price",
             "التكلفة", "تكلفة", "سعر التكلفة", "سعر الشراء"],
    "profit": ["profit", "net profit", "gross profit", "margin amount", "الربح", "الأرباح", "صافي الربح"],
    "customer": ["customer", "customer name", "customer id", "client", "buyer", "email", "customer_id",
                 "العميل", "اسم العميل", "رقم العميل", "الزبون", "عميل"],
    "city": ["city", "region", "location", "governorate", "area", "state", "town",
             "المدينة", "مدينة", "المحافظة", "المنطقة"],
    "payment": ["payment", "payment method", "payment type", "pay method", "طريقة الدفع", "الدفع", "وسيلة الدفع"],
    "status": ["status", "order status", "state of order", "الحالة", "حالة الطلب"],
    "currency": ["currency", "currency code", "ccy", "curr", "devise", "moneda", "para birimi", "doviz",
                 "العملة", "عملة", "نوع العملة", "كود العملة"],
    # "الفرع" used to sit in the city list. A branch is not a city: it is the unit a company compares,
    # and folding it into city made every branch comparison wrong. It has its own column now.
    "branch": ["branch", "branch name", "store", "shop", "outlet", "point of sale", "pos",
               "فرع", "الفرع", "اسم الفرع", "فرع البيع", "المعرض",
               "succursale", "sucursal", "sube", "filial"],
    "channel": ["channel", "sales channel", "source", "marketplace", "platform", "sales platform", "medium",
                "قناة", "قناة البيع", "القناة", "المصدر", "منصة", "منصة البيع", "وسيط",
                "canal", "canale", "kanal"],
    "salesperson": ["salesperson", "sales person", "sales rep", "salesman", "rep", "agent", "seller", "employee",
                    "account manager", "مندوب", "المندوب", "مندوب المبيعات", "البائع", "الموظف", "مسؤول الحساب",
                    "vendeur", "vendedor", "satisci", "temsilci", "satici"],
    "supplier": ["supplier", "vendor", "supplier name", "vendor name", "مورد", "المورد", "اسم المورد",
                 "fournisseur", "proveedor", "tedarikci"],
    "discount": ["discount", "discount amount", "disc", "markdown", "rebate", "discount percent", "discount pct",
                 "discount %", "خصم", "الخصم", "قيمة الخصم", "مبلغ الخصم", "نسبة الخصم",
                 "remise", "descuento", "indirim"],
    "stock": ["stock", "stock qty", "stock quantity", "on hand", "inventory", "quantity on hand", "qty on hand",
              "available quantity", "المخزون", "مخزون", "رصيد المخزون", "الكمية المتاحة", "المتاح",
              "existencias", "stok", "stock disponible"],
}

# A cancelled order never happened, so it is not revenue. A return did happen and the money came back:
# its row carries a negative amount and must stay in revenue, or every total is overstated by the
# value of the returns. The two were one list, and that made revenue too high on any file with returns.
CANCEL_WORDS = {"cancelled", "canceled", "cancel", "void", "failed", "rejected",
                "ملغي", "ملغى", "ملغية", "الغاء", "إلغاء", "فشل", "مرفوض"}
# no bare "رد" here: as a substring it matches مورد and تردد, which are not returns
RETURN_WORDS = ("return", "refund", "credit note", "مرتجع", "مرتجعات", "مسترجع", "استرجاع", "ارجاع", "إرجاع", "مردود")


def _norm(s: str) -> str:
    s = str(s).strip().lower()
    s = re.sub(r"[_\-\.]+", " ", s)
    s = re.sub(r"\s+", " ", s)
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return s


_ALIAS_LOOKUP = {k: {_norm(a) for a in v} for k, v in ALIASES.items()}

# the same normalising as _norm, done over a whole column at once: one row-at-a-time python loop over
# a million status values was the slowest step of a big import (see the performance table in the README)
# (pattern, replacement, is_a_regular_expression) - the flag is spelled out: reading it off the pattern
# once made the whitespace step a literal search for the text backslash-s, which quietly stopped the
# collapsing that _norm does.
_NORM_STEPS = ((r"[_\-\.]+", " ", True), (r"\s+", " ", True),
               ("أ", "ا", False), ("إ", "ا", False), ("آ", "ا", False), ("ة", "ه", False), ("ى", "ي", False))


def _norm_series(s: pd.Series) -> pd.Series:
    out = s.astype("string").str.lower()
    for pat, rep, is_re in _NORM_STEPS:
        out = out.str.replace(pat, rep, regex=is_re)
    return out.str.strip()


def _words_regex(words) -> str:
    """One alternation that matches any of the words as a substring, the way `w in text` did.

    An empty list gives a pattern that matches nothing: an empty alternation would match every row.
    """
    parts = [re.escape(_norm(w)) for w in words if str(w).strip()]
    return "|".join(parts) if parts else "(?!)"


_RETURN_RX = _words_regex(RETURN_WORDS)

# The column that marks a row whose amount was turned round because its status says returned. The name
# carries the app's own prefix on purpose: a file the user imported could have a column called
# return_sign_fixed, and an upgrade that trusted such a column would skip the fix and change nothing.
RETURN_FIX_COL = "waznoun_return_fixed"

# A status can name a return and deny it in the same label: "غير مرتجع" and "not returned" both contain
# a return word. Matching the word alone would turn a completed sale into money going back, so a label
# carrying one of these is read as not a return.
NEGATION_WORDS = ("غير", "لم ", "لا ", "بدون", "not ", "no ", "non ")
_NEG_RX = _words_regex(NEGATION_WORDS)


def detect_mapping(df: pd.DataFrame) -> dict[str, str | None]:
    """Return {canonical: source column or None}. Exact alias first, then contains, then value sniffing."""
    cols = list(df.columns)
    normed = {c: _norm(c) for c in cols}
    mapping: dict[str, str | None] = {k: None for k in CANONICAL}
    used: set = set()
    # 1) exact alias match
    for key in CANONICAL:
        for c in cols:
            if c in used:
                continue
            if normed[c] in _ALIAS_LOOKUP[key]:
                mapping[key] = c
                used.add(c)
                break
    # 2) contains match for remaining (longest alias wins)
    for key in CANONICAL:
        if mapping[key] is not None:
            continue
        best, best_len = None, 0
        for c in cols:
            if c in used:
                continue
            for a in _ALIAS_LOOKUP[key]:
                if len(a) >= 3 and a in normed[c] and len(a) > best_len:
                    best, best_len = c, len(a)
        if best is not None:
            mapping[key] = best
            used.add(best)
    # 3) value sniffing: a column full of currency codes or symbols is the currency column
    if mapping["currency"] is None:
        for c in cols:
            if c in used or pd.api.types.is_numeric_dtype(df[c]):
                continue
            vals = df[c].dropna().astype("string").str.strip()
            if vals.empty:
                continue
            hits = sum(1 for v in vals.head(200) if _currency_in(str(v)))
            if hits >= max(3, int(len(vals.head(200)) * 0.6)):
                mapping["currency"] = c
                used.add(c)
                break
    # 4) value sniffing for date
    if mapping["date"] is None:
        for c in cols:
            if c in used:
                continue
            if pd.api.types.is_datetime64_any_dtype(df[c]):
                mapping["date"] = c
                used.add(c)
                break
    return mapping




DATE_PART = re.compile(r"^\s*(\d{1,4})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{1,4})")
# year-first text: 2025-03-04 is 4 March in every locale, so it is never read day-first
ISO_DATE = re.compile(r"^\s*\d{4}\s*[-/.]\s*\d{1,2}\s*[-/.]\s*\d{1,2}(?:[ T]\d{1,2}:\d{2}.*)?\s*$")

# Excel stores a date as a day count from 1899-12-30. These bounds are 1954-2119, wide enough for any real
# business file and narrow enough that an order number or an amount is never mistaken for a date.
SERIAL_MIN, SERIAL_MAX = 20000, 80000


def column_order(vals: pd.Series) -> str:
    """Read the order of a whole date column: dmy, mdy, mixed, iso or none.

    One rule for the warning in the UI and for the conversion, so what the page says is what the frame gets.
    """
    vals = pd.Series(vals).dropna().astype("string").str.strip()
    if vals.empty:
        return "none"
    firsts, seconds, iso = [], [], 0
    for v in vals.head(500):
        m = DATE_PART.match(str(v))
        if not m:
            continue
        a, b = m.group(1), m.group(2)
        if len(a) == 4:
            iso += 1
            continue
        firsts.append(int(a))
        seconds.append(int(b))
    if not firsts:
        return "iso" if iso else "none"
    if iso >= len(firsts):
        return "iso"
    clear_dmy = sum(1 for a in firsts if a > 12)
    clear_mdy = sum(1 for b in seconds if b > 12)
    if clear_dmy and not clear_mdy:
        return "dmy"
    if clear_mdy and not clear_dmy:
        return "mdy"
    if clear_dmy and clear_mdy:
        return "mixed"
    return "ambiguous"


def _parse_text(txt: pd.Series, dayfirst: bool | None) -> pd.Series:
    """Parse text dates. Without an explicit dayfirst, follow the column's own order row by row."""
    if dayfirst is None:
        order = column_order(txt)
        dayfirst = order not in ("mdy",)          # dmy, mixed, ambiguous, iso and none all read day-first by default
    d = pd.to_datetime(txt, errors="coerce", format="mixed", dayfirst=True)
    m = pd.to_datetime(txt, errors="coerce", format="mixed", dayfirst=False)
    if dayfirst:
        out = d.copy()
    else:
        out = m.copy()
    parts = txt.str.extract(DATE_PART)
    if parts.empty:
        return out.where(out.notna(), m).where(out.notna(), d)
    first = pd.to_numeric(parts[0], errors="coerce")
    second = pd.to_numeric(parts[1], errors="coerce")
    numeric_pair = first.notna() & parts[2].notna() & (parts[0].str.len() != 4)
    out = out.where(~(numeric_pair & (second > 12)), m)   # second value over 12: it has to be the month
    out = out.where(~(numeric_pair & (first > 12)), d)    # first value over 12: it has to be the day
    out = out.where(out.notna(), m).where(out.notna(), d)
    # A four-digit year first settles the order on its own, so an ISO column is never read day-first.
    # pandas 3 applies dayfirst to year-first text too, which would turn 2025-03-04 into 3 April.
    iso_rows = txt.str.match(ISO_DATE, na=False)
    if iso_rows.any():
        out = out.mask(iso_rows & m.notna(), m)
    return out


def parse_dates(series: pd.Series, dayfirst: bool | None = None) -> pd.Series:
    """Parse dates robustly: Excel serials, ISO, day-first and month-first text, all mixed in one column.

    Pass dayfirst=True/False to force one reading when the file is ambiguous.
    """
    if pd.api.types.is_datetime64_any_dtype(series):
        return series
    s = series.copy()
    num = pd.to_numeric(s, errors="coerce")
    serial = num.between(SERIAL_MIN, SERIAL_MAX)
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    if serial.any():
        out[serial] = pd.to_datetime(num[serial], unit="D", origin="1899-12-30", errors="coerce")
    rest = ~serial
    if rest.any():
        out[rest] = _parse_text(s[rest].astype("string").str.strip(), dayfirst)
    return out


def date_order(df: pd.DataFrame, mapping: dict) -> dict:
    """Can the date column be read two ways? Returns {state, best, dmy, mdy, sample}."""
    col = mapping.get("date") if mapping else None
    if not col or col not in df.columns:
        return {"state": "none", "best": "dmy", "dmy": 0, "mdy": 0, "sample": ""}
    if pd.api.types.is_numeric_dtype(df[col]):
        return {"state": "none", "best": "dmy", "dmy": 0, "mdy": 0, "sample": ""}
    vals = df[col].dropna().astype("string").str.strip()
    if vals.empty:
        return {"state": "none", "best": "dmy", "dmy": 0, "mdy": 0, "sample": ""}
    state = column_order(vals)
    firsts, seconds, sample = 0, 0, ""
    for v in vals.head(500):
        m = DATE_PART.match(str(v))
        if not m:
            continue
        a, b = m.group(1), m.group(2)
        if len(a) == 4:
            continue
        if not sample:
            sample = str(v)
        firsts += int(a) > 12
        seconds += int(b) > 12
    best = "mdy" if state == "mdy" else "dmy"
    return {"state": state, "best": best, "dmy": firsts, "mdy": seconds, "sample": sample}


CURRENCY_SYMBOLS = (
    ("EGP", ("ج.م", "ج م")), ("SAR", ("ر.س", "\ufdfc")), ("AED", ("د.إ",)), ("KWD", ("د.ك",)), ("QAR", ("ر.ق",)),
    ("USD", ("$",)), ("EUR", ("\u20ac",)), ("GBP", ("\u00a3",)), ("TRY", ("\u20ba",)),
)
CURRENCY_CODES = ("EGP", "SAR", "AED", "USD", "EUR", "GBP", "TRY", "KWD", "QAR")


def _currency_in(text: str) -> str:
    for code, syms in CURRENCY_SYMBOLS:
        if any(sym in text for sym in syms):
            return code
    low = text.lower()
    for code in CURRENCY_CODES:                       # a code only counts as a whole word, so "Bottle" is not "tl"
        if re.search(rf"(?<![a-z]){code.lower()}(?![a-z])", low):
            return code
    return ""


def detect_currency(df: pd.DataFrame) -> str:
    """Guess the money unit from the file itself (column names, then the first text values). Never from the UI language."""
    if df is None or df.empty:
        return ""
    hit = _currency_in(" ".join(str(c) for c in df.columns))
    if hit:
        return hit
    for c in df.columns:
        col = df[c].dropna()
        if col.empty or pd.api.types.is_numeric_dtype(col):
            continue
        hit = _currency_in(" ".join(str(v) for v in col.head(50)))
        if hit:
            return hit
    return ""


def _codes_of(col: pd.Series) -> pd.Series:
    """The currency written in each cell, read once per distinct value instead of once per row.

    A 500,000-row file used to spend most of its time re-reading the same few hundred strings, so the
    lookup runs on the distinct values and is mapped back.
    """
    s = col.astype("string")
    uniq = [v for v in pd.unique(s.dropna()) if isinstance(v, str)]
    table = {v: _currency_in(v) for v in uniq}
    if not any(table.values()):
        return pd.Series("", index=col.index, dtype=object)
    return s.map(table).fillna("").astype(object)


def _row_currency(df: pd.DataFrame, mapping: dict) -> pd.Series:
    """The currency written on each row: a currency column first, then the money columns ("" when a row says nothing)."""
    src = mapping.get("currency")
    if src and src in df.columns:
        codes = _codes_of(df[src])
        if codes.ne("").any():
            return codes
    for key in ("revenue", "price", "cost"):
        src = mapping.get(key)
        if not src or src not in df.columns:
            continue
        codes = _codes_of(df[src])
        if codes.ne("").any():
            return codes
    return pd.Series("", index=df.index, dtype=object)


def frame_currencies(frame: pd.DataFrame | None) -> dict[str, int]:
    """How many rows are written in each currency. More than one means the totals must not be added up."""
    if frame is None or "currency" not in frame:
        return {}
    c = frame["currency"].fillna("").astype(str)
    c = c[c != ""]
    return {k: int(v) for k, v in c.value_counts().items()}


def parse_hours(series: pd.Series) -> pd.Series:
    """Hour of day (0-23) from a time column: "13:45", "1:45 PM", "١٣:٤٥", 14, 0.5 or a full timestamp."""
    if pd.api.types.is_datetime64_any_dtype(series):
        return series.dt.hour
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩", "0123456789")
    s = series.astype("string").str.strip().map(lambda v: v.translate(trans) if isinstance(v, str) else v)
    num = pd.to_numeric(s, errors="coerce")
    if num.notna().mean() > 0.9:
        vals = num.dropna()
        if vals.max() <= 1 and vals.min() >= 0:            # fraction of a day, as Excel sometimes stores times
            return (num * 24).round().clip(0, 23).astype("Int64")
        return num.round().clip(0, 23).astype("Int64")
    # pandas understands "1:45 PM" and full timestamps; only the bare "HH:MM" fallback needs the AM/PM fix-up
    hour = pd.to_datetime(s, errors="coerce", format="mixed", dayfirst=True).dt.hour
    hh = pd.to_numeric(s.str.extract(r"^\s*(\d{1,2})\s*[:.]", expand=False), errors="coerce")
    low = s.str.lower()
    pm = low.str.contains("pm", regex=False, na=False)
    am = low.str.contains("am", regex=False, na=False)
    fallback = hh.where(hh < 24)
    fallback = fallback.mask(pm & (fallback < 12), fallback + 12)
    fallback = fallback.mask(am & (fallback == 12), 0)
    hour = hour.fillna(fallback)
    return hour.round().clip(0, 23).astype("Int64")


def to_number(series: pd.Series) -> pd.Series:
    """Parse numbers that may include currency symbols, thousands separators or Arabic-Indic digits."""
    if pd.api.types.is_numeric_dtype(series):
        return pd.to_numeric(series, errors="coerce")
    s = series.astype("string").str.strip()
    trans = str.maketrans("٠١٢٣٤٥٦٧٨٩٫٬", "0123456789.,")
    s = s.map(lambda v: v.translate(trans) if isinstance(v, str) else v)
    # accounting style: (1,234.50) or ($1,234.50) is a negative number
    paren = s.str.contains(r"^\s*[^\d()]*\(\s*[^()]*\d[^()]*\)[^\d()]*$", regex=True, na=False)
    s = s.str.replace(r"[^\d,.\-]", "", regex=True)
    # "1,234.50" -> 1234.50 ; "1.234,50" -> 1234.50 ; "12,5" -> 12.5
    def fix(v):
        if not isinstance(v, str) or v == "":
            return np.nan
        if "," in v and "." in v:
            if v.rfind(",") > v.rfind("."):
                v = v.replace(".", "").replace(",", ".")
            else:
                v = v.replace(",", "")
        elif "," in v:
            parts = v.split(",")
            v = v.replace(",", "") if len(parts[-1]) == 3 and len(parts) > 1 else v.replace(",", ".")
        try:
            return float(v)
        except ValueError:
            return np.nan
    out = pd.to_numeric(s.map(fix), errors="coerce")
    # plain float64 with nan, never a nullable dtype: callers compare and format these values directly
    out = pd.Series(np.asarray(out.astype("float64")), index=s.index)
    neg = np.asarray(paren.fillna(False), dtype=bool)
    return out.where(~neg, -out.abs())


def standardize(df: pd.DataFrame, mapping: dict[str, str | None], dayfirst: bool | None = None) -> pd.DataFrame:
    """Build the canonical frame. Derives revenue, cost and profit when possible. Never mutates input."""
    out = pd.DataFrame(index=df.index)
    for key in CANONICAL:
        src = mapping.get(key)
        if src is None or src not in df.columns:
            continue
        col = df[src]
        if key == "currency":
            out[key] = col.astype("string").map(lambda v: _currency_in(str(v)) if isinstance(v, str) else "").replace({"": pd.NA})
        elif key == "date":
            out[key] = parse_dates(col, dayfirst)
        elif key == "time":
            out["hour"] = parse_hours(col)
        elif key in ("quantity", "price", "revenue", "cost", "profit", "discount", "stock"):
            out[key] = to_number(col)
        else:
            out[key] = col.astype("string").str.strip().replace({"": pd.NA, "nan": pd.NA, "None": pd.NA})
    if "date" not in out and mapping.get("time") and mapping["time"] in df.columns:
        # a single timestamp column carries both the day and the hour
        out["date"] = parse_dates(df[mapping["time"]], dayfirst)
    if "quantity" not in out and ("price" in out or "revenue" in out):
        out["quantity"] = 1.0
    if "revenue" not in out and "price" in out:
        out["revenue"] = out["price"] * out["quantity"]
    if "profit" not in out and "cost" in out and "revenue" in out:
        # is "cost" per unit or the line total? Use the column name first, then the data.
        cost = out["cost"]
        unit_like = _cost_is_unit(str(mapping.get("cost")), out)
        total_cost = cost * out["quantity"] if unit_like else cost
        out["cost"] = total_cost
        out["profit"] = out["revenue"] - total_cost
    if "cost" not in out and "profit" in out and "revenue" in out:
        out["cost"] = out["revenue"] - out["profit"]
    if "discount" in out:
        # A discount column is either money or a percentage, and adding the two up would be nonsense.
        # Only the header decides; guessing from the values turns a 5.50 discount into 5.5% of the sale.
        if _discount_is_pct(str(mapping.get("discount")), out["discount"]):
            out["discount_pct"] = out["discount"]
            out["discount"] = (out["revenue"] * out["discount_pct"] / 100).round(2) if "revenue" in out else np.nan
    status = _norm_series(out["status"]) if "status" in out else None
    if status is not None:
        cancel = {_norm(w) for w in CANCEL_WORDS}
        out["cancelled"] = status.isin(cancel).fillna(False).astype(bool)
        # a return is not a cancellation: it keeps its negative row in the totals
        said_return = status.str.contains(_RETURN_RX, regex=True, na=False)
        denied = status.str.contains(_NEG_RX, regex=True, na=False)
        out["returned"] = (said_return & ~denied).astype(bool)
    else:
        out["cancelled"] = False
        out["returned"] = False
    # A row marked as a return that still carries a positive amount: the status column is the truth,
    # so the amount is money going back and is counted as negative. The row is marked so the report can
    # say how many rows were treated this way, instead of the number changing quietly.
    amount_cols = [c for c in ("revenue", "profit", "quantity") if c in out]
    if "returned" in out and bool(out["returned"].any()) and amount_cols:
        positive = None
        for c in amount_cols:
            positive = (out[c] > 0) if positive is None else (positive | (out[c] > 0))
        moved = (out["returned"] & positive).fillna(False).astype(bool)
        # a frame that was already standardised keeps the mark: re-running this must not erase the
        # note while the numbers stay changed
        if RETURN_FIX_COL in df.columns:
            moved = moved | df[RETURN_FIX_COL].fillna(False).astype(bool).reindex(out.index, fill_value=False)
        out[RETURN_FIX_COL] = moved
        for c in amount_cols:
            flip = out["returned"] & (out[c] > 0)
            if bool(flip.any()):
                out.loc[flip, c] = -out.loc[flip, c]
    else:
        out[RETURN_FIX_COL] = False

    if "date" in out:
        out["month"] = out["date"].dt.to_period("M").dt.to_timestamp()
    out["currency"] = _row_currency(df, mapping)
    return out


PCT_WORDS = ("pct", "percent", "%", "نسبه", "نسبة", "في الميه", "pour cent", "por ciento", "yuzde")


def _discount_is_pct(name: str, series: pd.Series) -> bool:
    """Is this column a percentage of the sale or an amount of money? The header says it; nothing else does."""
    n = _norm(name)
    return any(w in n for w in PCT_WORDS)


def _cost_is_unit(name: str, out: pd.DataFrame) -> bool:
    n = _norm(name)
    if "unit" in n or "per item" in n or "سعر" in n or "شراء" in n:
        return True
    if "total" in n or "cogs" in n or "اجمالي" in n:
        return False
    if "price" not in out or "quantity" not in out:
        return False
    ok = (out["price"] > 0) & out["cost"].notna() & (out["cost"] >= 0)
    r = (out["cost"] / out["price"])[ok]
    q = out.loc[ok, "quantity"]
    one, many = r[q == 1], r[q >= 2]
    if len(one) < 5 or len(many) < 5:
        return False
    # a per-unit cost does not grow with quantity; a line total grows roughly with it
    return many.median() / max(one.median(), 1e-9) < 1.4


def validate(mapping: dict[str, str | None]) -> list[str]:
    """Return a list of problem keys (translated in the UI)."""
    problems = []
    if mapping.get("date") is None:
        problems.append("missing_date")
    if mapping.get("revenue") is None and mapping.get("price") is None:
        problems.append("missing_revenue")
    return problems


def capabilities(frame: pd.DataFrame) -> dict[str, bool]:
    """What can we analyse with this data?"""
    has = lambda c: bool(c in frame.columns and frame[c].notna().any())
    return {
        "revenue": has("revenue"),
        "profit": has("profit"),
        "products": has("product"),
        "customers": has("customer"),
        "cities": has("city"),
        "payments": has("payment"),
        "categories": has("category"),
        "status": has("status"),
        "dates": has("date"),
        "orders": has("order_id"),
        "discounts": has("discount"),
        "channels": has("channel"),
        "salespeople": has("salesperson"),
        "branches": has("branch"),
        "suppliers": has("supplier"),
        "stock": has("stock"),
    }


KIND_WORDS = {
    "sales": ["order", "product", "revenue", "sales", "quantity", "price", "منتج", "مبيعات", "طلب", "كمية"],
    "invoices": ["invoice", "due", "paid", "balance", "supplier", "vendor", "فاتورة", "مستحق", "مورد", "رصيد"],
    "inventory": ["stock", "sku", "warehouse", "reorder", "on hand", "مخزون", "مستودع", "رصيد المخزون"],
    "payroll": ["salary", "employee", "payroll", "department", "wage", "راتب", "موظف", "اجور", "قسم"],
    "projects": ["project", "milestone", "budget", "deadline", "task", "مشروع", "ميزانية", "مهمة"],
}


def detect_kind(columns) -> tuple[str, float]:
    """Guess what kind of sheet this is from its column names: (kind, confidence 0..1). Rule based."""
    cols = " ".join(_norm(str(c)) for c in columns)
    best, score = "sales", 0
    for k, words in KIND_WORDS.items():
        n = sum(1 for w in words if _norm(w) in cols)
        if n > score:
            best, score = k, n
    return best, min(1.0, score / 4)
