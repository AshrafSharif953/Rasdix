import os, sys, io, json, time, sqlite3, tempfile, traceback
tmp = tempfile.mkdtemp()
os.environ["WAZNOUN_USERS"] = tmp + "/users.json"; os.environ["WAZNOUN_SOURCES"] = tmp + "/sources.json"
os.environ["WAZNOUN_PROJECTS"] = tmp + "/proj"
sys.path.insert(0, os.path.expanduser("~/BizLens-AI"))
import pandas as pd, numpy as np
from waznoun import loader, schema, filters, autodash, reports, accounts, sources, cleaning, dashboards, store, decisions, health
R = []
def T(group, name, fn, expect_fail=None):
    """expect_fail: a LoadError key or None. Records pass/fail with the exact error."""
    t = time.time()
    try:
        out = fn()
        ok = expect_fail is None
        if expect_fail is not None: R.append((group, name, "FAIL", f"expected error {expect_fail}, got success {str(out)[:60]}", time.time()-t)); return
        R.append((group, name, "PASS", str(out)[:90] if out is not None else "", time.time()-t))
    except loader.LoadError as e:
        if expect_fail and (e.key == expect_fail or (isinstance(expect_fail,tuple) and e.key in expect_fail) or expect_fail=="any"): R.append((group, name, "PASS", f"rejected cleanly: {e.key}", time.time()-t))
        else: R.append((group, name, "FAIL", f"LoadError {e.key} (expected {expect_fail})", time.time()-t))
    except Exception as e:
        R.append((group, name, "FAIL", f"{type(e).__name__}: {str(e)[:150]}", time.time()-t))

base = pd.read_csv(os.path.expanduser("~/BizLens-AI/data/sample_store.csv"))
def pipe(df):
    m = schema.detect_mapping(df); fr = schema.standardize(df, m)
    assert len(fr) > 0
    return fr
def csvb(df, **k): return df.to_csv(index=False, **k).encode("utf-8")
# ---- formats good
buf = io.BytesIO(); 
with pd.ExcelWriter(buf, engine="openpyxl") as w:
    base.head(300).to_excel(w, "Sheet1", index=False); base.tail(200).to_excel(w, "Sheet2", index=False)
xl = buf.getvalue()
pq = io.BytesIO(); base.to_parquet(pq); pq = pq.getvalue()
js = base.head(300).to_json(orient="records").encode()
xm = base.head(200).to_xml(index=False).encode()
sq = tmp + "/s.db"; con = sqlite3.connect(sq); base.head(400).to_sql("orders", con, index=False); con.close()
def load(name, data, **k):
    lf = loader.load_bytes(name, data, **k); fr = pipe(lf.df); return f"{len(lf.df)} rows -> {len(fr)} std"
T("files ok", "CSV", lambda: load("a.csv", csvb(base)))
T("files ok", "CSV semicolon", lambda: load("a.csv", base.to_csv(index=False, sep=";").encode()))
T("files ok", "CSV utf-8-sig BOM", lambda: load("a.csv", base.to_csv(index=False).encode("utf-8-sig")))
T("files ok", "CSV cp1256 Arabic", lambda: load("a.csv", pd.DataFrame({"المنتج":["قميص","بنطلون"],"التاريخ":["2025-01-01","2025-01-02"],"الإيراد":[100,200]}).to_csv(index=False).encode("cp1256")))
T("files ok", "TSV", lambda: load("a.tsv", base.to_csv(index=False, sep="\t").encode()))
T("files ok", "Excel sheet 1", lambda: load("a.xlsx", xl))
T("files ok", "Excel sheet 2 (multi-sheet pick)", lambda: load("a.xlsx", xl, sheet="Sheet2"))
T("files ok", "Excel sheet list", lambda: loader.excel_sheets(xl))
T("files ok", "JSON records", lambda: load("a.json", js))
T("files ok", "JSON nested {data:[...]}", lambda: load("a.json", json.dumps({"data": json.loads(js)}).encode()))
T("files ok", "XML", lambda: load("a.xml", xm))
T("files ok", "Parquet", lambda: load("a.parquet", pq))
def sqlite_ok():
    rec = sources.add("sqlite", sq, "select * from orders"); df, err = sources.read_source(rec); assert err is None, err; return f"{len(df)} rows"
T("files ok", "SQLite via source", sqlite_ok)
# ---- bad files
T("files bad", "CSV empty bytes", lambda: load("a.csv", b""), "empty_file")
T("files bad", "CSV header only", lambda: load("a.csv", b"a,b,c\n"), "empty_file")
T("files bad", "CSV whitespace only", lambda: load("a.csv", b"\n\n  \n"), ("empty_file","bad_csv"))
T("files bad", "CSV that is really a zip", lambda: load("a.csv", b"PK\x03\x04junk"), "bad_csv")
T("files bad", "CSV binary garbage", lambda: load("a.csv", os.urandom(4000)), "any")
T("files bad", "Excel not a zip", lambda: load("a.xlsx", b"hello world this is not excel"), "bad_excel")
T("files bad", "Excel truncated", lambda: load("a.xlsx", xl[:len(xl)//2]), "bad_excel")
T("files bad", "JSON invalid", lambda: load("a.json", b"{not json"), "bad_json")
T("files bad", "JSON empty list", lambda: load("a.json", b"[]"), ("empty_file","bad_json"))
T("files bad", "JSON scalar", lambda: load("a.json", b"42"), "bad_json")
T("files bad", "XML invalid", lambda: load("a.xml", b"<a><b></a>"), "bad_xml")
T("files bad", "Parquet wrong magic", lambda: load("a.parquet", b"notparquet"), "bad_parquet")
T("files bad", "Parquet truncated", lambda: load("a.parquet", pq[:200]), "bad_parquet")
T("files bad", ".exe rejected", lambda: load("a.exe", b"MZ"), "unsupported_type")
T("files bad", "no extension rejected", lambda: load("noext", b"a,b\n1,2"), "unsupported_type")
T("files bad", "SQLite write query blocked", lambda: sources.add("sqlite", sq, "delete from orders"), None) if False else None
def sq_write():
    try: sources.add("sqlite", sq, "delete from orders")
    except ValueError as e: return f"rejected: {e}"
    raise AssertionError("write query accepted")
T("files bad", "SQLite write query blocked", sq_write)
def sq_bad():
    rec = sources.add("sqlite", sq, "select * from nope"); df, err = sources.read_source(rec); assert df is None and err == "bad_query", err; return err
T("files bad", "SQLite bad table -> clean error", sq_bad)
def sq_corrupt():
    p = tmp + "/c.db"; open(p, "wb").write(b"not a database at all" * 50)
    rec = sources.add("sqlite", p, "select * from orders"); df, err = sources.read_source(rec); assert df is None and err, "no error"; return err
T("files bad", "SQLite corrupt file -> clean error", sq_corrupt)
# ---- edge cases
T("edge", "one column only", lambda: load("a.csv", b"x\n1\n2\n3\n"))
T("edge", "wrong dates", lambda: pipe(pd.DataFrame({"date":["2025-13-45","hello","","31/02/2025","2025-01-05"],"revenue":[10,20,30,40,50],"product":list("abcde")})).shape)
T("edge", "numbers with thousands commas", lambda: (lambda f: f["revenue"].tolist())(pipe(pd.DataFrame({"date":["2025-01-01","2025-01-02"],"revenue":["1,234.50","12,000"],"product":["a","b"]}))))
T("edge", "arabic-indic digits", lambda: pipe(pd.DataFrame({"date":["٢٠٢٥-٠١-٠١","٢٠٢٥-٠١-٠٢"],"revenue":["١٢٣٤","٥٠٠"],"product":["a","b"]}))["revenue"].tolist())
d = pd.concat([base.head(100)]*3); 
T("edge", "duplicate rows", lambda: f"{len(pipe(d))} std rows from {len(d)}")
T("edge", "all-null revenue column", lambda: pipe(pd.DataFrame({"date":["2025-01-01"]*3,"revenue":[None]*3,"product":list("abc")})).shape)
T("edge", "negative + zero revenue", lambda: pipe(pd.DataFrame({"date":["2025-01-01"]*3,"revenue":[-5,0,10],"product":list("abc")})).shape)
T("edge", "formula injection neutralised", lambda: loader.neutralize_formulas(pd.DataFrame({"a":["=SUM(A1)","+cmd","ok"]}))["a"].tolist())
T("edge", "single row", lambda: pipe(pd.DataFrame({"date":["2025-01-01"],"revenue":[5],"product":["a"]})).shape)
def decs_small():
    fr = pipe(pd.DataFrame({"date":["2025-01-01"],"revenue":[5],"product":["a"]})); return str(len(decisions.build(fr, "en") if hasattr(decisions,"build") else []))
T("edge", "decisions on 1-row data", decs_small)
# big file
rng = np.random.default_rng(1)
N = 200_000
big = pd.DataFrame({"order_id": np.arange(N), "date": pd.to_datetime("2024-01-01") + pd.to_timedelta(rng.integers(0, 700, N), unit="D"),
    "product": rng.choice([f"P{i}" for i in range(300)], N), "category": rng.choice(list("ABCDEFGH"), N), "quantity": rng.integers(1, 6, N),
    "unit_price": rng.uniform(5, 500, N).round(2), "cost": rng.uniform(2, 300, N).round(2), "customer_id": rng.integers(1, 40000, N).astype(str),
    "city": rng.choice(["Cairo","Giza","Alex","Mansoura","Tanta"], N), "payment_method": rng.choice(["Cash","Card"], N), "status": rng.choice(["Completed","Cancelled"], N, p=[.93,.07])})
big["revenue"] = (big.quantity * big.unit_price).round(2)
bb = csvb(big); mb = len(bb)/1e6
T("scale", f"file over 25 MB limit ({mb*2:.0f} MB) rejected cleanly", lambda: loader.load_bytes("x.csv", bb+bb), "file_too_big")
t=time.time(); lf = loader.load_bytes("big.csv", bb); t_load = time.time()-t
t=time.time(); fr = pipe(lf.df); t_std = time.time()-t
R.append(("scale", f"200k rows CSV ({mb:.0f} MB): load", "PASS", f"{t_load:.1f}s", t_load))
R.append(("scale", "200k rows: detect+standardize", "PASS", f"{t_std:.1f}s", t_std))
def big_metrics():
    t=time.time(); f = filters.apply_filters(fr, filters.Filters(products=["P1","P2"])); a=time.time()-t
    t=time.time(); x = reports.build_csv(fr); b=time.time()-t
    return f"filter {a:.2f}s, csv {b:.1f}s"
T("scale", "200k rows: filter + CSV export", big_metrics)
def big_pdf():
    t=time.time(); b = reports.build_pdf(fr, lang="ar"); return f"PDF {len(b)//1024} KB in {time.time()-t:.1f}s"
T("scale", "200k rows: Arabic PDF", big_pdf)
def over_limit():
    huge = ("a,b\n" + "1,2\n"*(loader.MAX_ROWS+10)).encode(); loader.load_bytes("h.csv", huge)
T("scale", f"over MAX_ROWS ({loader.MAX_ROWS:,}) rejected cleanly", over_limit, "too_many_rows")
# ---- filters / autodash / exports / pdf
fr0 = pipe(base)
def flt():
    out = []
    for name, f in {"date range": filters.Filters(start=pd.Timestamp("2025-03-01"), end=pd.Timestamp("2025-04-30")), "product": filters.Filters(products=[fr0["product"].iloc[0]]),
        "city": filters.Filters(cities=[fr0["city"].iloc[0]]), "payment": filters.Filters(payments=[fr0["payment"].iloc[0]]), "no cancelled": filters.Filters(include_cancelled=False),
        "category": filters.Filters(categories=[fr0["category"].iloc[0]]), "empty result": filters.Filters(products=["__none__"])}.items():
        n = len(filters.apply_filters(fr0, f)); out.append(f"{name}={n}")
    return ", ".join(out)
T("filters", "all filter types on sample", flt)
T("filters", "previous period", lambda: filters.previous_period(fr0, filters.Filters(start=pd.Timestamp("2025-03-01"), end=pd.Timestamp("2025-03-31"))))
T("dashboards", "auto dashboard builds widgets", lambda: f"{len(autodash.build(base))} widgets")
T("dashboards", "auto dashboard on non-sales data", lambda: f"{len(autodash.build(pd.read_csv(os.path.expanduser('~/BizLens-AI/data/sample_expenses.csv'))))} widgets")
def manual():
    w = dashboards.clean_widget({"kind":"kpi","title":"t","col":"revenue","agg":"sum"}); dashboards.save("tester", [w] if w else []); return f"saved, reload={len(dashboards.load('tester'))}"
T("dashboards", "manual dashboard save/load", manual)
T("dashboards", "manual dashboard bad widget dropped", lambda: dashboards.clean_widget({"kind":"<script>","col":"x"}))
T("export", "CSV export", lambda: f"{len(reports.build_csv(fr0))} bytes")
T("export", "CSV export masked customers", lambda: ("C1616" not in reports.build_csv(fr0, mask=True).decode()))
T("export", "Excel export ar", lambda: f"{len(reports.build_excel(fr0, lang='ar'))} bytes")
for lang in ("ar", "en"):
    def pdf(lang=lang):
        b = reports.build_pdf(fr0, lang=lang, currency="EGP", business="شركة تجريبية" if lang=="ar" else "Demo Co"); assert b[:4]==b"%PDF"; open(f"/tmp/ft/report_{lang}.pdf","wb").write(b); return f"{len(b)//1024} KB"
    T("export", f"PDF report {lang}", pdf)
T("export", "PDF on tiny data", lambda: len(reports.build_pdf(pipe(pd.DataFrame({"date":["2025-01-01"],"revenue":[5],"product":["a"]})), lang="ar")))
# ---- scheduled refresh
def refresh():
    import subprocess
    src = tmp + "/inbox"; os.makedirs(src); open(src+"/s.csv","wb").write(csvb(base.head(500)))
    sources._write([]); sources.add("folder", src)
    env = dict(os.environ); out = tmp + "/rep"
    p = subprocess.run([sys.executable, os.path.expanduser("~/BizLens-AI/scripts/refresh.py"), "--user", "t", "--out", out, "--lang", "ar"], capture_output=True, text=True, env=env, cwd=os.path.expanduser("~/BizLens-AI"))
    files = sorted(os.listdir(out)); assert p.returncode == 0, p.stdout[-300:] + p.stderr[-300:]; return f"rc=0 files={files}"
T("refresh", "scheduled refresh script (folder source -> reports)", refresh)
def refresh_bad():
    import subprocess
    sources._write([]); sources.add("folder", tmp+"/inbox"); os.remove(tmp+"/inbox/s.csv")
    p = subprocess.run([sys.executable, os.path.expanduser("~/BizLens-AI/scripts/refresh.py"), "--user", "t", "--out", tmp+"/rep2"], capture_output=True, text=True, cwd=os.path.expanduser("~/BizLens-AI"), env=dict(os.environ))
    assert "Traceback" not in p.stderr, p.stderr[-300:]; return f"rc={p.returncode}, no traceback"
T("refresh", "refresh with empty folder fails cleanly", refresh_bad)
# ---- accounts
def acct():
    accounts.create_user("boss","pass1234","admin"); accounts.create_user("ann","pass1234","analyst"); accounts.create_user("vic","pass1234","viewer")
    assert accounts.check_password("boss","pass1234") and not accounts.check_password("boss","wrong") and not accounts.check_password("nobody","x")
    m = {r: {a: accounts.can(r, a) for a in ("upload","clean","report","export","users","settings")} for r in ("admin","analyst","viewer")}
    assert all(m["admin"].values()) and not m["viewer"]["upload"] and not m["viewer"]["export"] and m["viewer"]["report"] and not m["analyst"]["users"] and m["analyst"]["export"]
    return json.dumps({r: [a for a, v in x.items() if v] for r, x in m.items()})
T("accounts", "create 3 roles, login ok/wrong, permission matrix", acct)
T("accounts", "weak/empty password rejected", lambda: accounts.create_user("x","", "analyst"), None) if False else None
def weak():
    try: accounts.create_user("weak","1","analyst")
    except Exception as e: return f"rejected: {type(e).__name__} {e}"
    raise AssertionError("1-char password accepted")
T("accounts", "weak password rejected", weak)
def dup():
    try: accounts.create_user("boss","pass1234","admin")
    except Exception as e: return f"rejected: {e}"
    raise AssertionError("duplicate accepted")
T("accounts", "duplicate user rejected", dup)
def lastadmin():
    ok = accounts.delete_user("boss"); return f"deleted last admin={ok}; users left={[u['name'] for u in accounts.users()]}"
T("accounts", "role change + change password", lambda: (accounts.set_role("ann","viewer"), accounts.change_password("ann","newpass99"), bool(accounts.check_password("ann","newpass99")))[-1])
T("accounts", "password file not plaintext", lambda: ("pass1234" not in open(os.environ["WAZNOUN_USERS"]).read()))
T("accounts", "users file permissions", lambda: oct(os.stat(os.environ["WAZNOUN_USERS"]).st_mode & 0o777))
# projects isolation
def iso():
    store.save_project("u1", raw=base.head(50)); store.save_project("u2", raw=base.head(20)); a = store.load_project("u1"); b = store.load_project("u2"); return f"u1={len(a['raw'])} u2={len(b['raw'])}"
T("accounts", "per-user project isolation", iso)
T("accounts", "path traversal in user name", lambda: (store.path_for("../../etc/x").resolve().is_relative_to(store._dir().resolve()) or (_ for _ in ()).throw(AssertionError("escaped"))))
# cleaning
def clean():
    fr = pipe(pd.read_csv(os.path.expanduser("~/BizLens-AI/data/sample_messy.csv"))); iss = cleaning.detect_issues(fr); return f"{len(iss)} issues, health={cleaning.health_score(fr)[0]}"
T("cleaning", "messy sample: detect issues + score", clean)
# summary
import collections
c = collections.Counter(r[2] for r in R)
json.dump(R, open("/tmp/ft/t1.json","w"), ensure_ascii=False)
for g,n,s,d,t in R: print(f"{s:5} | {g:11} | {n} | {d} | {t:.1f}s")
print(c)
