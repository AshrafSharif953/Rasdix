"""Compare the waznoun modules in the code with those inside a built Waznoun.exe.

Usage: python scripts/check_bundle.py dist/Waznoun/Waznoun.exe
Prints "X of Y" and exits 1 if any module is missing. Needs PyInstaller installed.
"""
import os
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def required_modules(root: str = ROOT) -> list[str]:
    mods = []
    base = os.path.join(root, "waznoun")
    for dp, _dn, files in os.walk(base):
        if "__pycache__" in dp:
            continue
        for f in files:
            if not f.endswith(".py"):
                continue
            rel = os.path.relpath(os.path.join(dp, f), root)[:-3].replace(os.sep, ".")
            mods.append(rel[:-9] if rel.endswith(".__init__") else rel)
    return sorted(mods)


def bundled_modules(exe: str) -> set[str]:
    from PyInstaller.archive.readers import CArchiveReader, ZlibArchiveReader
    car = CArchiveReader(exe)
    for name in car.toc:
        if name.startswith("PYZ"):
            path = os.path.join(tempfile.mkdtemp(), "x.pyz")
            with open(path, "wb") as t:
                t.write(car.extract(name))
            toc = set(ZlibArchiveReader(path).toc.keys())
            print(f"bundle pyz entries: {len(toc)}, archive item: {name}")
            return toc
    print("no PYZ in archive; items:", list(car.toc)[:15])
    return set()


def main() -> int:
    need = required_modules()
    have = bundled_modules(sys.argv[1])
    missing = [m for m in need if m not in have]
    print(f"waznoun modules in bundle: {len(need) - len(missing)} of {len(need)}")
    for m in missing:
        print("MISSING:", m)
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
