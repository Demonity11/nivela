# -*- mode: python ; coding: utf-8 -*-
# Build em pasta (--onedir): abre em ~1 s. Uso: pyinstaller --noconfirm nivela.spec
# O build em arquivo único fica no gerar_exe.bat.

a = Analysis(
    ["src/nivela/__main__.py"],
    pathex=["src"],
    datas=[("assets/icone.ico", "assets")],
    hiddenimports=["tzdata"],
    excludes=["tkinter", "pytest"],
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="Nivela",
    icon="assets/icone.ico",
    console=False,
    upx=False,
)
coll = COLLECT(exe, a.binaries, a.datas, name="Nivela", upx=False)
