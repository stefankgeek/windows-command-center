"""Écrit build/file_version_info.txt (propriétés « Détails » de l'EXE) à partir de src/version.py."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from src.version import APP_DESCRIPTION, APP_DISPLAY_NAME, APP_PUBLISHER, VERSION_TUPLE, __version__  # noqa: E402

TEMPLATE = """# Généré par tools/make_version_info.py — ne pas modifier à la main
VSVersionInfo(
  ffi=FixedFileInfo(
    filevers={v4}, prodvers={v4}, mask=0x3f, flags=0x0, OS=0x40004, fileType=0x1, subtype=0x0, date=(0, 0)
  ),
  kids=[
    StringFileInfo([
      StringTable('040C04B0', [
        StringStruct('CompanyName', {publisher!r}),
        StringStruct('FileDescription', {description!r}),
        StringStruct('FileVersion', {version!r}),
        StringStruct('InternalName', 'WindowsCommandCenter'),
        StringStruct('OriginalFilename', 'Windows Command Center.exe'),
        StringStruct('ProductName', {name!r}),
        StringStruct('ProductVersion', {version!r}),
        StringStruct('LegalCopyright', 'Usage personnel'),
      ])
    ]),
    VarFileInfo([VarStruct('Translation', [1036, 1200])])
  ]
)
"""


def main() -> int:
    v4 = tuple(list(VERSION_TUPLE) + [0] * (4 - len(VERSION_TUPLE)))
    out = ROOT / "build" / "file_version_info.txt"
    out.parent.mkdir(exist_ok=True)
    out.write_text(TEMPLATE.format(v4=v4, publisher=APP_PUBLISHER, description=APP_DESCRIPTION,
                                   version=__version__, name=APP_DISPLAY_NAME), encoding="utf-8")
    print(f"Informations de version écrites : {out} ({__version__})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
