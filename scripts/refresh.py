"""Offline refresh: re-read the saved sources, rebuild the project and write today's reports.

Run it by hand, or let Windows Task Scheduler run it every morning. Nothing leaves the machine and no
window opens: it prints one line per step and writes the same lines to refresh.log next to the reports.

    python scripts/refresh.py --user default --out data/reports --lang ar
"""
from __future__ import annotations

import argparse
import datetime
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from waznoun import reports, schema, sources, store  # noqa: E402
from waznoun.console import utf8_console  # noqa: E402


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Refresh Waznoun sources and write the reports, offline.")
    ap.add_argument("--user", default="default", help="project name (the same name the app saves under)")
    ap.add_argument("--out", default=str(ROOT / "data" / "reports"), help="where the reports go")
    ap.add_argument("--lang", default="ar", help="report language: ar or en")
    ap.add_argument("--currency", default="", help="currency symbol for the reports")
    a = ap.parse_args(argv)

    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    log_path = out / "refresh.log"

    def note(msg: str) -> None:
        line = f"{datetime.datetime.now().isoformat(timespec='seconds')}  {msg}"
        print(line)
        try:
            with log_path.open("a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except OSError:
            pass

    recs = sources.list_sources()
    if not recs:
        note("لا يوجد مصدر محفوظ. افتح Waznoun ← المصادر وضيف مصدر أولًا.")
        return 2

    frames = []
    for rec in recs:
        label = rec.get("label") or rec.get("path") or rec.get("id")
        df, err = sources.read_source(rec)
        if df is None or df.empty:
            note(f"تعذر قراءة {label}: {err or 'لا صفوف'}")
            continue
        note(f"{label}: {len(df):,} صف")
        frames.append(df)

    if not frames:
        note("مفيش بيانات من أي مصدر. مفيش تقارير النهاردة.")
        return 3

    raw = pd.concat(frames, ignore_index=True) if len(frames) > 1 else frames[0]
    mapping = schema.detect_mapping(raw)
    try:
        frame = schema.standardize(raw, mapping)
    except Exception as exc:
        note(f"تعذر تجهيز البيانات: {exc}")
        return 4

    prev = store.load_project(a.user) or {}
    currency = a.currency or prev.get("currency") or ""
    try:
        store.save_project(a.user, raw=raw, mapping=mapping, names=list(map(str, raw.columns)),
                           clean=frame, currency=currency)
    except ValueError as exc:
        note(f"تعذر حفظ المشروع: {exc}")
        return 5

    stamp = datetime.date.today().isoformat()
    wrote = []
    for name, blob in ((f"waznoun-{stamp}.xlsx", reports.build_excel(frame, lang=a.lang, currency=currency)),
                       (f"waznoun-{stamp}.csv", reports.build_csv(frame))):
        try:
            (out / name).write_bytes(blob)
            wrote.append(name)
        except Exception as exc:
            note(f"تعذر كتابة {name}: {exc}")
    note(f"تم: {len(frame):,} صف، {len(wrote)} ملف في {out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
