"""Safe file loading. Files are parsed as data only; nothing inside them is ever executed."""
from __future__ import annotations

import csv
import io
import json
from dataclasses import dataclass

import pandas as pd

def is_text_dtype(dtype) -> bool:
    """True for a column that holds text, whatever the pandas version calls it (object, string or str)."""
    return bool(pd.api.types.is_object_dtype(dtype) or pd.api.types.is_string_dtype(dtype))


MAX_BYTES = 25 * 1024 * 1024
MAX_ROWS = 500_000
ALLOWED = {".csv", ".xlsx", ".xlsm", ".tsv", ".txt", ".json", ".xml", ".parquet"}
BLOCKED_HINT = {".xls": "xls_old", ".xlsb": "xlsb", ".ods": "ods", ".pdf": "other", ".exe": "other",
                ".zip": "other", ".py": "other", ".js": "other"}


class LoadError(Exception):
    """Raised with a message key that the UI translates."""

    def __init__(self, key: str, **kw):
        super().__init__(key)
        self.key = key
        self.kw = kw


@dataclass
class LoadedFile:
    name: str
    df: pd.DataFrame
    sheet: str | None = None
    sheets: list[str] | None = None
    encoding: str | None = None


def _ext(name: str) -> str:
    return ("." + name.rsplit(".", 1)[-1].lower()) if "." in name else ""


def check_file(name: str, data: bytes) -> str:
    ext = _ext(name)
    if ext in BLOCKED_HINT or ext not in ALLOWED:
        raise LoadError("unsupported_type", ext=ext or "?")
    if len(data) == 0:
        raise LoadError("empty_file")
    if len(data) > MAX_BYTES:
        raise LoadError("file_too_big", mb=MAX_BYTES // (1024 * 1024))
    if ext in (".xlsx", ".xlsm") and data[:2] != b"PK":
        raise LoadError("bad_excel")
    if ext in (".csv", ".tsv", ".txt") and data[:2] == b"PK":
        raise LoadError("bad_csv")
    if ext == ".parquet" and data[:4] != b"PAR1":
        raise LoadError("bad_parquet")
    return ext


def detect_encoding(data: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1256", "utf-16", "latin-1"):
        try:
            data.decode(enc)
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return "latin-1"


def excel_sheets(data: bytes) -> list[str]:
    from openpyxl import load_workbook
    try:
        wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except Exception as exc:  # corrupt or password protected
        raise LoadError("bad_excel") from exc
    names = list(wb.sheetnames)
    wb.close()
    return names


def _read_json(data: bytes) -> pd.DataFrame:
    """JSON as a table: a list of records, or an object holding one list of records."""
    try:
        obj = json.loads(data.decode("utf-8-sig", errors="replace"))
    except ValueError as exc:
        raise LoadError("bad_json") from exc
    rows = obj
    if isinstance(obj, dict):
        for key in ("data", "rows", "records", "items", "results", "orders", "products"):
            if isinstance(obj.get(key), list):
                rows = obj[key]
                break
        else:
            lists = [v for v in obj.values() if isinstance(v, list) and v and isinstance(v[0], dict)]
            if lists:
                rows = lists[0]
            elif all(not isinstance(v, (dict, list)) for v in obj.values()):
                rows = [obj]           # one flat object: a single row
    if isinstance(rows, dict):
        rows = [rows]
    if not isinstance(rows, list) or not rows or not isinstance(rows[0], dict):
        raise LoadError("bad_json")
    flat = []
    for r in rows[:MAX_ROWS + 1]:
        if isinstance(r, dict):
            flat.append({k: (v if not isinstance(v, (dict, list)) else json.dumps(v, ensure_ascii=False)) for k, v in r.items()})
    return pd.DataFrame(flat)


def _read_xml(data: bytes) -> pd.DataFrame:
    """XML as a table: the repeating child elements become the rows."""
    import xml.etree.ElementTree as ET
    try:
        root = ET.fromstring(data)
    except ET.ParseError as exc:
        raise LoadError("bad_xml") from exc
    children = list(root)
    if len(children) == 1 and len(list(children[0])) > 1:
        children = list(children[0])       # unwrap a single <rows> wrapper
    rows = []
    for el in children[:MAX_ROWS + 1]:
        row = {child.tag: (child.text or "").strip() for child in el}
        if not row:
            row = {el.tag: (el.text or "").strip()}
        for k, v in (el.attrib or {}).items():
            row.setdefault(k, v)
        rows.append(row)
    if not rows:
        raise LoadError("bad_xml")
    return pd.DataFrame(rows)


def load_bytes(name: str, data: bytes, sheet: str | None = None) -> LoadedFile:
    ext = check_file(name, data)
    if ext in (".xlsx", ".xlsm"):
        sheets = excel_sheets(data)
        use = sheet if sheet in sheets else sheets[0]
        try:
            # data_only: cached values only, formulas are never evaluated or run
            df = pd.read_excel(io.BytesIO(data), sheet_name=use, engine="openpyxl", nrows=MAX_ROWS + 1)
        except Exception as exc:
            raise LoadError("bad_excel") from exc
        lf = LoadedFile(name, df, use, sheets)
    elif ext == ".json":
        df = _read_json(data)
        lf = LoadedFile(name, df, None, None, "utf-8")
    elif ext == ".xml":
        df = _read_xml(data)
        lf = LoadedFile(name, df, None, None, "utf-8")
    elif ext == ".parquet":
        try:
            df = pd.read_parquet(io.BytesIO(data))
        except Exception as exc:
            raise LoadError("bad_parquet") from exc
        if len(df) > MAX_ROWS + 1:
            df = df.head(MAX_ROWS + 1)
        lf = LoadedFile(name, df, None, None, "utf-8")
    else:
        enc = detect_encoding(data)
        text = data.decode(enc, errors="replace")
        try:
            dialect = csv.Sniffer().sniff(text[:20000], delimiters=",;\t|")
            sep = dialect.delimiter
        except csv.Error:
            sep = "\t" if ext == ".tsv" else ","
        try:
            df = pd.read_csv(io.StringIO(text), sep=sep, nrows=MAX_ROWS + 1, dtype=str, keep_default_na=False)
        except Exception as exc:
            raise LoadError("bad_csv") from exc
        df = df.replace({"": pd.NA})
        lf = LoadedFile(name, df, None, None, enc)
    if len(lf.df) > MAX_ROWS:
        raise LoadError("too_many_rows", rows=MAX_ROWS)
    lf.df = fix_header(lf.df.dropna(how="all").dropna(axis=1, how="all").reset_index(drop=True))
    lf.df = drop_total_rows(lf.df)
    lf.df.columns = [str(c).strip() for c in lf.df.columns]
    if lf.df.empty:
        raise LoadError("empty_file")
    return lf


TOTAL_WORDS = ("total", "grand total", "subtotal", "sum", "الاجمالي", "إجمالي", "اجمالي", "الإجمالي", "المجموع", "مجموع", "الجملة", "جمله")


def _bad_header(cols) -> bool:
    cols = [str(c) for c in cols]
    bad = sum(1 for c in cols if c.startswith("Unnamed") or c.strip().replace(".", "", 1).isdigit())
    return bad >= max(2, len(cols) * 0.4)


def fix_header(df: pd.DataFrame) -> pd.DataFrame:
    """Messy sheets often start with a title or blank rows. Find the real header row in the first 15 rows."""
    if not _bad_header(df.columns):
        return df
    n = len(df.columns)
    for i in range(min(15, len(df))):
        row = df.iloc[i]
        texts = [v for v in row if isinstance(v, str) and v.strip() and not v.strip().replace(".", "", 1).isdigit()]
        if len(texts) >= max(2, n * 0.6):
            out = df.iloc[i + 1:].copy()
            names, seen = [], {}
            for j, v in enumerate(row):
                nm = str(v).strip() if isinstance(v, str) and v.strip() else f"col_{j + 1}"
                seen[nm] = seen.get(nm, 0) + 1
                names.append(nm if seen[nm] == 1 else f"{nm}_{seen[nm]}")
            out.columns = names
            return out.dropna(how="all").reset_index(drop=True)
    return df


def drop_total_rows(df: pd.DataFrame) -> pd.DataFrame:
    """Remove summary rows ("Total", "الإجمالي") that would be double counted."""
    if df.empty:
        return df
    def is_total(row) -> bool:
        vals = [str(v).strip().lower() for v in row.iloc[:3] if isinstance(v, str)]
        return any(v in TOTAL_WORDS for v in vals)
    mask = df.apply(is_total, axis=1)
    return df[~mask].reset_index(drop=True) if mask.any() else df


def neutralize_formulas(df: pd.DataFrame) -> pd.DataFrame:
    """Prefix text cells that start with =, +, -, @ so spreadsheets never treat them as formulas on export."""
    out = df.copy()
    for c in out.columns:
        if is_text_dtype(out[c].dtype):
            out[c] = out[c].map(lambda v: "'" + v if isinstance(v, str) and v[:1] in ("=", "+", "-", "@") else v)
    return out
