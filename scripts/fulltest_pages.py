import os, sys, json, tempfile, time
tmp = tempfile.mkdtemp()
os.environ["WAZNOUN_USERS"] = tmp + "/users.json"; os.environ["WAZNOUN_SOURCES"] = tmp + "/sources.json"; os.environ["WAZNOUN_PROJECTS"] = tmp + "/proj"
ROOT = os.path.expanduser("~/BizLens-AI"); sys.path.insert(0, ROOT); os.chdir(ROOT)
import pandas as pd
from streamlit.testing.v1 import AppTest
from waznoun import schema, accounts
PAGES = ["home","data","upload","preview","cleaning","overview","sales","products","customers","insights","dashboards","shop","assistant","reports","sources","settings","privacy"]
DATA = {"sales (sample_store.csv)": "data/sample_store.csv", "expenses (non-sales)": "data/sample_expenses.csv", "messy": "data/sample_messy.csv"}
R = []
def mk(lang, df=None, user=None):
    os.environ["WAZNOUN_LANG"] = lang
    at = AppTest.from_file(ROOT + "/app.py", default_timeout=120); 
    if df is not None:
        m = schema.detect_mapping(df); fr = schema.standardize(df, m)
        at.session_state["raw"] = df; at.session_state["mapping"] = m; at.session_state["frame_orig"] = fr; at.session_state["file_names"] = ["t.csv"]
    if user: at.session_state["user"] = user
    at.session_state["lang"] = lang
    at.run(); return at
def numbers(at):
    txt = " ".join(str(e.value) for e in list(at.markdown) + list(at.metric)) if True else ""
    import re
    return len(re.findall(r"\d[\d,\.]*", txt))
def visit(at, page):
    at.session_state["nav_radio"] = page; at.session_state["page"] = page
    t = time.time(); at.run(); return time.time() - t
for dname, path in DATA.items():
    df = pd.read_csv(path)
    for lang in ("ar", "en"):
        at = mk(lang, df)
        for p in PAGES:
            try:
                dt = visit(at, p); exc = [e.value[:220] for e in at.exception]
                nums = numbers(at); err = len(at.error)
                st = "FAIL" if exc else "PASS"
                R.append((f"pages {lang}", f"{p} [{dname}]", st, (exc[0] if exc else f"{nums} numbers, {err} st.error, {len(at.button)} buttons"), dt))
            except Exception as e:
                R.append((f"pages {lang}", f"{p} [{dname}]", "FAIL", f"{type(e).__name__}: {str(e)[:200]}", 0))
# empty state: no data
for lang in ("ar","en"):
    at = mk(lang, None)
    for p in PAGES:
        dt = visit(at, p); exc = [e.value[:200] for e in at.exception]
        R.append((f"pages {lang}", f"{p} [no data loaded]", "FAIL" if exc else "PASS", exc[0] if exc else "empty state ok", dt))
# roles
for name, role in (("boss","admin"),("ann","analyst"),("vic","viewer")):
    accounts.create_user(name, "pass1234", role)
df = pd.read_csv("data/sample_store.csv")
for name, role in (("boss","admin"),("ann","analyst"),("vic","viewer")):
    at = mk("en", df, user=name)
    for p in ("upload","cleaning","reports","settings"):
        visit(at, p); exc = [e.value[:200] for e in at.exception]
        ups = len(at.get("file_uploader")); dl = len(at.get("download_button")); btn = [b.label for b in at.button][:6]
        R.append(("roles", f"{role}: {p}", "FAIL" if exc else "PASS", exc[0] if exc else f"uploaders={ups}, download_buttons={dl}", 0))
json.dump(R, open("/tmp/ft/t2.json","w"), ensure_ascii=False)
import collections; print(collections.Counter(r[2] for r in R))
for r in R:
    if r[2] == "FAIL": print(r)
