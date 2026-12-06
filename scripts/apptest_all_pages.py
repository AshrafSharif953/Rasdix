"""Smoke test (run once per language: python scripts/apptest_all_pages.py en): open every page in both languages with the demo data and fail on any exception."""
import os
import sys
from pathlib import Path
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")
PAGES = ["home", "data", "upload", "preview", "cleaning", "overview", "sales", "products", "customers", "insights", "compare", "assistant", "shop", "reports", "sources", "settings"]
bad = 0
for lang in sys.argv[1:] or ["ar"]:
    os.environ["WAZNOUN_LANG"] = lang
    at = AppTest.from_file(APP, default_timeout=120)
    at.run()
    for b in at.button:
        if b.key == "demo_demo_store" or b.label in ("Try the demo data", "جرّب البيانات التجريبية"):
            b.click()
            break
    at.session_state["nav_radio"] = "upload"
    at.run()
    for b in at.button:
        if b.key == "demo_demo_store":
            b.click()
    at.run()
    for page in PAGES:
        at.session_state["nav_radio"] = page
        at.run()
        status = "EXC" if at.exception else "ok"
        bad += bool(at.exception)
        print(lang, page, status, [e.value[:300] for e in at.exception])
sys.exit(1 if bad else 0)
