"""Write the Windows version resource PyInstaller attaches to Rasdix.exe.

Without it the exe has an empty Properties tab: no version, no product name, and Windows cannot tell
an old build from a new one. The number comes from rasdix/__init__.py, the same one the release tag uses.
"""
from __future__ import annotations

import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

TEMPLATE = """VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={quad},
    prodvers={quad},
    mask=0x3f,
    flags=0x0,
    OS=0x40004,
    fileType=0x1,
    subtype=0x0,
    date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040904B0', [
        StringStruct('CompanyName', 'Rasdix'),
        StringStruct('FileDescription', 'Rasdix - See Your Business Clearly'),
        StringStruct('FileVersion', '{version}'),
        StringStruct('InternalName', 'Rasdix'),
        StringStruct('LegalCopyright', 'All rights reserved - Copyright (c) 2026 Ashraf Sharif'),
        StringStruct('OriginalFilename', 'Rasdix.exe'),
        StringStruct('ProductName', 'Rasdix'),
        StringStruct('ProductVersion', '{version}')
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1033, 1200])])
  ]
)
"""


def read_version() -> str:
    """The version written in rasdix/__init__.py, read as text so no package import is needed."""
    path = os.path.join(ROOT, "rasdix", "__init__.py")
    with open(path, encoding="utf-8") as fh:
        found = re.search(r'__version__\s*=\s*"([^"]+)"', fh.read())
    if not found:
        raise SystemExit("no __version__ in rasdix/__init__.py")
    return found.group(1)


def quad(version: str) -> tuple[int, int, int, int]:
    """0.62.1 -> (0, 62, 1, 0); Windows wants exactly four numbers."""
    parts = [int(p) for p in re.findall(r"\d+", version)[:3]]
    while len(parts) < 3:
        parts.append(0)
    return (parts[0], parts[1], parts[2], 0)


def write(path: str, version: str | None = None) -> str:
    version = version or read_version()
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(TEMPLATE.format(version=version, quad=quad(version)))
    return path


if __name__ == "__main__":
    out = os.path.join(ROOT, "build", "version_info.txt")
    print(write(out))
