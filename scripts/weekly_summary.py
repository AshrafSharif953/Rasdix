"""Weekly summary and alerts, with no browser and no server.

    python scripts/weekly_summary.py sales.xlsx --lang ar --out reports

Writes three files into --out: weekly_summary_<date>.txt (the text to read or forward), weekly_summary_<date>.pdf
(the one-page decisions sheet) and alerts_<date>.txt (only when something needs attention). The exit code is 0 when
nothing is red, 2 when at least one alert is red, so Windows Task Scheduler or cron can act on it.

Sending the text by email is optional and only happens when WAZNOUN_SMTP_HOST, WAZNOUN_SMTP_USER, WAZNOUN_SMTP_PASSWORD
and WAZNOUN_MAIL_TO are set in the environment (nothing is ever stored by Waznoun). Without them, you get files only.
"""
from __future__ import annotations

import argparse
import datetime as dt
import os
import smtplib
import sys
from email.message import EmailMessage
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd  # noqa: E402

from waznoun import bridge, brief, decisions, health, i18n, loader, schema, uilabels  # noqa: E402
from waznoun.console import utf8_console  # noqa: E402

BIDI = dict.fromkeys(map(ord, "\u2066\u2067\u2068\u2069\u200e\u200f"))


def load_frame(path: Path) -> tuple[pd.DataFrame, pd.DataFrame, str]:
    raw = loader.load_bytes(path.name, path.read_bytes()).df
    mapping = schema.detect_mapping(raw)
    frame = schema.standardize(raw, mapping)
    cur = ""
    if "currency" in frame and frame["currency"].notna().any():
        cur = str(frame["currency"].mode().iloc[0])
    if not cur:
        cur = schema.detect_currency(raw)
    return frame, raw, cur


def build(frame: pd.DataFrame, raw: pd.DataFrame, lang: str, currency: str, name: str) -> tuple[str, list[dict]]:
    """Return the summary text and the list of alerts (decision items at red level)."""
    tr = lambda k, **kw: i18n.tr(lang, k, **kw)  # noqa: E731
    lines = [f"Waznoun | وَزْنون - {name}", dt.date.today().isoformat(), ""]
    b = bridge.bridge(frame)
    if b and b["prev_rev"]:
        pct = b["total"] / b["prev_rev"] * 100
        key = "hero_up" if pct > 1 else ("hero_down" if pct < -1 else "hero_flat")
        cur = i18n.month_label(pd.Period(str(b["cur"])).start_time, lang)
        lines.append(tr(key, pct=i18n.fmt_pct(abs(pct), lang=lang), cur=cur))
        lines.append(tr("br_ends", prev=i18n.fmt_money(b["prev_rev"], currency, lang), cur=i18n.fmt_money(b["cur_rev"], currency, lang)))
        lines.append("")
    try:
        h = health.health_score(frame)
        if h.get("score") is not None:
            lines.append(f"{tr('h_' + h['level'])}: {h['score']}/100")
            lines.append("")
    except Exception:
        pass
    items = decisions.rank(frame, raw)
    if items:
        lines.append(tr("act_title") if "act_title" in i18n.EN else "Top items")
        for i, it in enumerate(items, 1):
            tag = tr("h_" + it["level"]) if "h_" + it["level"] in i18n.EN else it["level"]
            lines.append(f"{i}. [{tag}] {i18n.render_decision(lang, it, currency)}")
    else:
        lines.append(tr("ans_nothing_review"))
    text = "\n".join(lines).translate(BIDI)
    return text, [it for it in items if it["level"] == "risk"]


def maybe_mail(subject: str, body: str, pdf: Path) -> bool:
    env = os.environ
    need = ("WAZNOUN_SMTP_HOST", "WAZNOUN_SMTP_USER", "WAZNOUN_SMTP_PASSWORD", "WAZNOUN_MAIL_TO")
    if not all(env.get(k) for k in need):
        return False
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = subject, env["WAZNOUN_SMTP_USER"], env["WAZNOUN_MAIL_TO"]
    msg.set_content(body)
    msg.add_attachment(pdf.read_bytes(), maintype="application", subtype="pdf", filename=pdf.name)
    with smtplib.SMTP(env["WAZNOUN_SMTP_HOST"], int(env.get("WAZNOUN_SMTP_PORT", "587")), timeout=30) as s:
        s.starttls()
        s.login(env["WAZNOUN_SMTP_USER"], env["WAZNOUN_SMTP_PASSWORD"])
        s.send_message(msg)
    return True


def main(argv=None) -> int:
    utf8_console()
    ap = argparse.ArgumentParser(description="Waznoun weekly summary and alerts")
    ap.add_argument("file", type=Path)
    ap.add_argument("--lang", default="ar", choices=list(i18n.LANG_NAMES))
    ap.add_argument("--out", type=Path, default=Path("reports"))
    ap.add_argument("--currency", default="")
    a = ap.parse_args(argv)
    frame, raw, cur = load_frame(a.file)
    cur = a.currency or cur
    text, alerts = build(frame, raw, a.lang, cur, a.file.name)
    # the same line the app shows: a figure that changed because of a return is never sent out unlabelled
    note = uilabels.return_note(frame, a.lang, schema.RETURN_FIX_COL)
    if note:
        text = text.rstrip() + "\n" + note + "\n"
    a.out.mkdir(parents=True, exist_ok=True)
    day = dt.date.today().isoformat()
    (a.out / f"weekly_summary_{day}.txt").write_text(text, encoding="utf-8")
    pdf = a.out / f"weekly_summary_{day}.pdf"
    pdf.write_bytes(brief.build_decisions(frame, a.lang, cur, raw, excluded=note))
    if alerts:
        lines = [i18n.render_decision(a.lang, it, cur) for it in alerts]
        (a.out / f"alerts_{day}.txt").write_text("\n".join(lines).translate(BIDI) + "\n", encoding="utf-8")
    sent = maybe_mail(f"Waznoun weekly summary {day}", text, pdf)
    print(text)
    print(f"\nfiles in {a.out}" + (" (email sent)" if sent else ""))
    return 2 if alerts else 0


if __name__ == "__main__":
    sys.exit(main())
