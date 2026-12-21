# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置（onedir 目录模式，不打包成单文件）。

Windows 上执行：  pyinstaller --clean --noconfirm NanningAQ.spec
产物：            dist/NanningAQ/NanningAQ.exe （整个 dist/NanningAQ 目录即绿色版程序）

说明：
* 采用 onedir（--onedir）模式，符合“不能打包成单文件”的要求；
* assets/ 下随程序分发模型、建模数据、样例输入与图标，运行时由 core.resource_root() 定位；
* 排除 matplotlib、IPython 等未使用的包，控制安装包体积在 100 MB 以内。
"""
import sys
from pathlib import Path

HERE = Path(SPECPATH)          # 04-软件交付/代码
ASSETS = HERE / "assets"

datas = [
    (str(ASSETS / "models"), "assets/models"),
    (str(ASSETS / "data"), "assets/data"),
    (str(ASSETS / "样例_批量输入.csv"), "assets"),
    (str(ASSETS / "app.ico"), "assets"),
]

# 应用只通过 joblib 反序列化模型，PyInstaller 静态分析看不到 sklearn/joblib 的依赖，
# 因此显式收集 sklearn 与 joblib 的全部子模块，保证反序列化时可正常导入。
from PyInstaller.utils.hooks import collect_submodules

hiddenimports = (
    collect_submodules("sklearn")
    + collect_submodules("joblib")
    + ["sklearn.pipeline", "sklearn.linear_model", "sklearn.preprocessing",
       "sklearn.ensemble", "sklearn.utils._typedefs", "sklearn.utils._heap",
       "sklearn.utils._sorting", "sklearn.utils._vector_sentinel"]
)

excludes = [
    "matplotlib", "IPython", "jupyter", "notebook", "pytest", "sphinx",
    "pandas.tests", "tkinter.test",
]

a = Analysis(
    ["app.py"],
    pathex=[str(HERE)],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)
pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="NanningAQ",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=str(ASSETS / "app.ico"),
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="NanningAQ",
)
