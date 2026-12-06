# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller recipe for the Windows build (Waznoun.exe).

Built on GitHub Actions on windows-latest; see .github/workflows/build-windows.yml.
One folder, not one file: Streamlit ships a lot of small data files and a single
self-extracting exe is slow to start and easy to break with antivirus.
"""
import os
from PyInstaller.utils.hooks import collect_all, collect_submodules, copy_metadata

datas = [
    ("app.py", "."),
    ("docs", "docs"),
    ("static", "static"),
    ("assets", "assets"),
    (".streamlit", ".streamlit"),
]
for name in os.listdir("data"):
    full = os.path.join("data", name)
    if name in ("projects", "audit.jsonl", "sources.json") or name.startswith("secret"):
        continue
    datas.append((full, "data"))

binaries = []
hiddenimports = []
# the database drivers are collected too: without them the exe says "driver missing" for every
# server, which is exactly the kind of bug a user cannot work around. collect_all skips any
# package that is not installed, so a build without pyodbc still succeeds.
for pkg in ("streamlit", "plotly", "altair", "pyarrow",
            "reportlab", "openpyxl", "arabic_reshaper", "bidi", "sqlalchemy",
            "psycopg2", "pymysql", "pyodbc", "keyring", "win32ctypes",
            "pandas", "numpy", "PIL"):
    try:
        d, b, h = collect_all(pkg)
    except Exception:
        continue
    datas += d
    binaries += b
    hiddenimports += h

hiddenimports += [
    "streamlit.web.cli", "streamlit.runtime.scriptrunner.magic_funcs",
    "streamlit.web.bootstrap",
    # the Credential Manager backend is chosen at runtime, so it has to be named here
    "keyring.backends.Windows", "keyring.backends.fail", "win32ctypes.pywin32",
]
# every module of the app, never a hand-written list (a missing one breaks the first import)
import sys as _s0
_s0.path.insert(0, os.path.abspath("scripts"))
import check_bundle as _cb0
# collect_submodules("waznoun") returned nothing in the isolated child (project not on its path),
# so list the modules straight from the source tree
hiddenimports += _cb0.required_modules(os.path.abspath("."))
# keyring finds its backends through the package metadata, so without it the frozen app falls back to
# the "no keychain" backend and every database password is silently unsaved on Windows. win32ctypes is
# the Windows Credential Manager backend and is a separate package.
for meta in ("streamlit", "plotly", "pandas", "numpy", "altair", "pyarrow", "keyring", "win32ctypes"):
    try:
        datas += copy_metadata(meta)
    except Exception:
        pass

# Windows needs the version resource in the exe itself, or Properties shows nothing and an update
# looks identical to the build before it. Generated from waznoun/__init__.py, the same number as the tag.
import sys as _s1
_s1.path.insert(0, os.path.abspath("scripts"))
import make_version_info as _mvi
VERSION_FILE = _mvi.write(os.path.join(os.path.abspath("build"), "version_info.txt"))
print("exe version:", _mvi.read_version())

a = Analysis(
    ["run_waznoun.py"],
    pathex=[os.path.abspath(".")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    runtime_hooks=[],
    excludes=["tkinter", "matplotlib.tests", "pytest", "tests", "duckdb", "sklearn", "scipy"],   # none of the three is imported by the app
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Waznoun",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    icon="assets/waznoun.ico" if os.path.exists("assets/waznoun.ico") else None,
    version=VERSION_FILE,
)
coll = COLLECT(exe, a.binaries, a.datas, strip=False, upx=False, name="Waznoun")

# build-time guard, run on the finished exe: fail the build if any waznoun module is not inside it
import sys as _sys
_sys.path.insert(0, os.path.abspath("scripts"))
import check_bundle as _cb
_exe = os.path.join(DISTPATH, "Waznoun", "Waznoun.exe")
_need = _cb.required_modules(os.path.abspath("."))
_have = _cb.bundled_modules(_exe)
_missing = [m for m in _need if m not in _have]
print(f"waznoun modules in bundle: {len(_need) - len(_missing)} of {len(_need)}")
if _missing:
    raise SystemExit("waznoun modules missing from bundle: " + ", ".join(_missing))
