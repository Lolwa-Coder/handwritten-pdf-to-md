# -*- mode: python ; coding: utf-8 -*-
#
# PyInstaller spec for pdf_to_md
# Build with:   pyinstaller pdf_to_md.spec
# Output:       dist/pdf_to_md.exe  (Windows)
#               dist/pdf_to_md      (macOS / Linux)

from PyInstaller.utils.hooks import collect_all

# Collect all PyMuPDF / fitz data files and binaries (includes the MuPDF DLLs)
fitz_datas, fitz_binaries, fitz_hiddenimports = collect_all("fitz")

# Collect all anthropic data (includes httpx certs, default headers JSON, etc.)
ant_datas, ant_binaries, ant_hiddenimports = collect_all("anthropic")

a = Analysis(
    ["pdf_to_md.py"],
    pathex=[],
    binaries=fitz_binaries + ant_binaries,
    datas=fitz_datas + ant_datas,
    hiddenimports=(
        fitz_hiddenimports
        + ant_hiddenimports
        + [
            "pymupdf",
            "anthropic",
            "anthropic.types",
            "httpx",
            "httpcore",
            "certifi",
            "charset_normalizer",
            "anyio",
            "sniffio",
        ]
    ),
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        # strip heavy unused packages to keep exe smaller
        "tkinter",
        "unittest",
        "email",
        "xmlrpc",
        "pydoc",
        "doctest",
        "test",
    ],
    noarchive=False,
    optimize=0,
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="pdf_to_md",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,          # compress with UPX if available (smaller exe)
    upx_exclude=[],
    runtime_tmpdir=None,
    console=True,      # keep console window (this is a CLI tool)
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=None,         # set to "icon.ico" if you have one
)
