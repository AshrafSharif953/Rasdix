"""One name, one thing.

The same product is often written two ways in one file: with or without a hamza, with a ta-marbuta or a ha,
with extra spaces or different case. Counted as two products it splits its own revenue and sets off false
alarms. This module decides when two spellings are the same word, and lets the user join two names by hand
when they are the same product in two languages (شامبو = Shampoo), which no rule can guess.
"""
from __future__ import annotations

import difflib
import re
import unicodedata

import pandas as pd

# letters that are written differently but read the same in Arabic
_AR = {"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه"}
_TASHKEEL = re.compile(r"[\u0610-\u061a\u064b-\u065f\u0670\u06d6-\u06ed]")
_TATWEEL = "\u0640"


def norm(value) -> str:
    """The comparison key for a name: no diacritics, no tatweel, one Arabic letter form, one case, one space."""
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    text = unicodedata.normalize("NFKC", str(value))
    text = text.replace(_TATWEEL, "")
    text = _TASHKEEL.sub("", text)
    text = "".join(_AR.get(ch, ch) for ch in text)
    return re.sub(r"\s+", " ", text).strip().casefold()


def groups(values) -> list[list[str]]:
    """Spellings that are the same word, each group with more than one member."""
    counts: dict[str, int] = {}
    seen: dict[str, list[str]] = {}
    for v in values:
        key = norm(v)
        if not key:
            continue
        raw = str(v)
        if raw not in seen.setdefault(key, []):
            seen[key].append(raw)
        counts[raw] = counts.get(raw, 0) + 1
    return [sorted(g, key=lambda v: -counts.get(v, 0)) for g in seen.values() if len(g) > 1]


def suspects(values, limit: int = 12) -> list[dict]:
    """Groups worth showing the user: the same word written more than one way."""
    out = []
    for g in groups(values):
        out.append({"key": norm(g[0]), "names": g})
    return out[:limit]


def parse_aliases(text: str) -> dict[str, str]:
    """Read lines of 'other spelling = the name to use'. Blank lines and # comments are ignored."""
    out: dict[str, str] = {}
    for line in str(text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        left, right = line.split("=", 1)
        left, right = left.strip(), right.strip()
        if left and right and norm(left) != norm(right):
            out[norm(left)] = right
    return out


def unify(df: pd.DataFrame, column: str) -> tuple[pd.DataFrame, int]:
    """Collapse spellings that are the same word onto the most used one. Returns the frame and how many names moved."""
    if column not in df:
        return df, 0
    d = df.copy()
    vals = d[column].dropna().astype(str)
    if vals.empty:
        return d, 0
    counts = vals.value_counts()
    by_key: dict[str, list[str]] = {}
    for raw in counts.index:
        by_key.setdefault(norm(raw), []).append(raw)
    mapping: dict[str, str] = {}
    for raws in by_key.values():
        canon = max(raws, key=lambda v: counts.get(v, 0))
        for raw in raws:
            if raw != canon:
                mapping[raw] = canon
    if not mapping:
        return d, 0
    moved = d[column].map(lambda v: mapping.get(v, v) if isinstance(v, str) else v)
    changed = int((moved.astype("string").fillna("") != d[column].astype("string").fillna("")).sum())
    d[column] = moved
    return d, changed


def apply_aliases(df: pd.DataFrame, column: str, aliases: dict[str, str]) -> tuple[pd.DataFrame, int]:
    """Rename the spellings the user listed. Returns the frame and how many rows changed."""
    if not aliases or column not in df:
        return df, 0
    d = df.copy()
    keys = d[column].map(norm)
    hit = keys.isin(list(aliases))
    n = int(hit.sum())
    if n:
        d.loc[hit, column] = keys[hit].map(aliases)
    return d, n


def _tokens(value: str) -> set[str]:
    return {w for w in re.split(r"[^0-9a-z\u0600-\u06ff]+", norm(value)) if w}


def _related(a: str, b: str) -> bool:
    """Do two names share something, so a shared price is worth mentioning?"""
    na, nb = norm(a), norm(b)
    if not na or not nb:
        return False
    if na in nb or nb in na or (_tokens(a) & _tokens(b)):
        return True
    return difflib.SequenceMatcher(None, na, nb).ratio() >= 0.55


def suggest(df: pd.DataFrame, column: str = "product", limit: int = 10) -> list[dict]:
    """Pairs that look like one product under two names, for the user to confirm.

    Two signals only, both of them evidence from the file:
      close  - the two spellings are nearly the same after normalisation (a typo, an extra word);
      money  - same price (and same cost when the file has one) in the same category, under two names that
               also look related, which in a retail file is usually the same item entered twice.
    Nothing is merged here. Each suggestion is a question with the reason attached.
    """
    if column not in df:
        return []
    d = df[df[column].notna()]
    if d.empty:
        return []
    counts = d[column].astype(str).value_counts()
    pool = list(counts.index)[:150]          # a page load must stay fast on a big file
    out: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(a: str, b: str, why: str) -> None:
        key = tuple(sorted((norm(a), norm(b))))
        if key in seen or norm(a) == norm(b):
            return
        seen.add(key)
        out.append({"a": a, "b": b, "why": why})

    keys = {n: norm(n) for n in pool}
    for i, a in enumerate(pool):
        for b in pool[i + 1:]:
            na, nb_ = keys[a], keys[b]
            if abs(len(na) - len(nb_)) > 4:      # too different to be one name; skip the expensive compare
                continue
            if difflib.SequenceMatcher(None, na, nb_).ratio() >= 0.86:
                add(a, b, "close")

    # A shared price on its own proves nothing: in a retail file dozens of items cost the same. It is only
    # worth suggesting together with a name that already looks related, so the pair is never noise.
    if "price" in d:
        money = d[[column, "price"] + [c for c in ("cost", "category") if c in d]].copy()
        money["_p"] = money["price"].round(2)
        money["_c"] = money["cost"].round(2) if "cost" in d else 0.0
        group_keys = ["_p", "_c"] + (["category"] if "category" in d else [])
        why = "money" if "cost" in d else "price"
        for _key, part in money.groupby(group_keys, dropna=False):
            names_here = list(dict.fromkeys(part[column].astype(str)))
            if 2 <= len(names_here) <= 4:
                # exactly two names on the same price and cost is evidence by itself; a third name on the
                # same numbers means the numbers identify nothing, so the names have to look related too
                certain = len(names_here) == 2 and "cost" in d
                for i, a in enumerate(names_here):
                    for b in names_here[i + 1:]:
                        if certain or _related(a, b):
                            add(a, b, why)
    out.sort(key=lambda r: (r["why"] != "close", -counts.get(r["a"], 0)))
    return out[:limit]
