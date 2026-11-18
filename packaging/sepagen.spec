# PyInstaller spec of the double-clickable SepaGen.app (macOS only).
#
#   uv run --group build pyinstaller packaging/sepagen.spec --noconfirm
#
# writes the app to dist/ (build/ holds intermediate files; both are
# gitignored).

import sys
import tomllib
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files

if sys.platform != "darwin":
    raise SystemExit("SepaGen.app can only be built on macOS.")

ROOT = Path(SPECPATH).parent

# The project is not installed as a package, so the version comes from
# pyproject.toml instead of the package metadata.
with open(ROOT / "pyproject.toml", "rb") as file:
    VERSION = tomllib.load(file)["project"]["version"]

a = Analysis(
    ["launch.py"],
    # main.py lives in the project root.
    pathex=[str(ROOT)],
    # sepaxml validates every SEPA file against its XSD schemas.
    datas=collect_data_files("sepaxml"),
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="SepaGen",
    console=False,  # a window, no terminal
)
coll = COLLECT(exe, a.binaries, a.datas, name="SepaGen")
app = BUNDLE(
    coll,
    name="SepaGen.app",
    bundle_identifier="org.fvdsr.sepagen",
    version=VERSION,
    info_plist={
        "CFBundleShortVersionString": VERSION,
        "NSHighResolutionCapable": True,
    },
)
