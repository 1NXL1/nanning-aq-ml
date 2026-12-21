# 04 软件交付：Windows 桌面应用与安装包

本阶段把前三阶段的模型与数据封装成 Windows 桌面应用，并给出从源代码到安装程序的完整打包流程。

## 1. 目录内容

```
04-软件交付/
├── README.md                  # 本文件：功能说明 + 完整打包步骤
├── 截图/                       # 软件运行截图（用户手册用）
│   ├── single.png  manual.png  batch.png  eval.png  official.png  about.png
└── 代码/
    ├── app.py                 # 桌面应用主程序（Tkinter，5 个功能页）
    ├── core.py                # 服务层：模型/数据加载、特征组装、预测、在线取数、批量预测
    ├── charts.py              # 自绘图表组件（折线/柱状/散点，Canvas 实现，无第三方绘图库）
    ├── assets/                # 随程序分发的资源
    │   ├── app.ico
    │   ├── 样例_批量输入.csv   # 用户手册用的样例输入（10 天观测）
    │   ├── models/stage3/     # 5 个模型 + model_card.json（prepare_assets.py 复制）
    │   └── data/              # 建模数据、AQI 表、官方预测、节假日（prepare_assets.py 复制）
    ├── prepare_assets.py      # 把仓库中的模型与数据复制到 assets/
    ├── requirements-win.txt   # Windows 打包依赖（版本锁定）
    ├── NanningAQ.spec         # PyInstaller 打包配置（onedir，非单文件）
    ├── build_windows.bat      # Windows 一键打包脚本
    ├── installer.iss          # Inno Setup 6 安装脚本（推荐，含安装位置与桌面快捷方式选项）
    └── installer.nsi          # NSIS 3 安装脚本（备选，中文向导）
```

## 2. 软件功能与验收对照

| 验收要求 | 实现情况 | 位置 |
|---|---|---|
| 数据获取与导入 ≥2 种方式 | **3 种**：①历史回放（内置建模数据集，与训练同口径）②手动录入当日观测（19 个要素，可只填部分）③在线获取 Open-Meteo 实况（空气质量+气象，自动汇总为最近完整日） | 「单日预测」页 |
| 文件格式错误/读取失败提示 | 批量 CSV 缺 `date` 列、日期非法、数值非数字、数值越界（按字段给定合理区间，如风向分量允许负值）逐行报错并定位到行号 | `core.predict_batch` |
| 模型运行与结果展示 | 加载 5 个模型，输出次日 O₃ MDA8、PM2.5 日均、AQI/等级、高值日概率，并在“结果明细与含义”中解释每项指标 | 「单日预测」结果区 |
| 数据可视化 ≥2 项 | **5 项**：近 30 天实测与次日预测折线、批量预测柱状图、O₃ 预测—实测散点（含 1:1 线）、PM2.5 实测—预测时序、官方对照等级命中率柱状图；均带标题、图例、坐标轴名称与单位 | 「单日预测」「批量预测」「模型评估」「官方预测对照」 |
| 扩展功能 | 批量 CSV 预测与结果导出、官方半月预测三方等级对照、模型卡片与局限说明页 | 「批量预测」「官方预测对照」「关于与说明」 |

模型口径：`models/stage3/` 中 `o3_lasso_weighted`（O₃ 主模型，高值加权）、`pm25_histgb`（PM2.5 主模型）、`high_logit`（高值日概率）；特征顺序取自 `model_card.json`，共 47 维。桌面端与命令行 demo（`03-建模实验/代码/m3_predict.py`）对同一观测日给出的结果一致。

## 3. 从源代码到安装程序的完整打包流程

> 打包环境：**64 位 Windows 10/11**（Python 官方发行版 3.12 x64）。Linux/macOS 无法交叉编译 Windows 可执行文件，必须在 Windows 上执行下面的步骤。全部命令都在 `04-软件交付/代码` 目录中执行。

### 3.1 准备 Python 环境

1. 安装 Python 3.12（<https://www.python.org/downloads/release/python-31210/>），安装时勾选 **Add python.exe to PATH**。
2. 校验：`py -3.12 -V` 应输出 `Python 3.12.x`。

### 3.2 一键打包（推荐）

双击 `build_windows.bat`，或在命令行执行：

```bat
cd /d 04-软件交付\代码
build_windows.bat
```

脚本依次完成 5 步（与手工命令一一对应）：

```bat
rem 1) 创建虚拟环境
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat

rem 2) 安装依赖（锁定版本，保证与训练时保存模型的环境一致）
python -m pip install --upgrade pip
pip install -r requirements-win.txt

rem 3) 把 ../../models 与 ../../data 中的模型、数据复制到 assets/
python prepare_assets.py

rem 4) PyInstaller 打包（onedir 目录模式，不能打单文件）
pyinstaller --clean --noconfirm NanningAQ.spec

rem 5) 生成安装程序（二选一，见 3.3）
```

产物：`dist\NanningAQ\NanningAQ.exe` 与整个 `dist\NanningAQ\` 目录（绿色版，可直接运行验证）。

`requirements-win.txt` 的关键版本：

| 包 | 版本 | 说明 |
|---|---|---|
| pandas | 3.1.1 | 与训练/保存模型时一致 |
| numpy | 2.5.5 | 同上 |
| scikit-learn | 1.9.1 | **必须与保存模型时一致**，否则 joblib 反序列化会报版本不一致或属性缺失 |
| joblib | 1.6.0 | 模型加载 |
| pyinstaller | 6.16.0 | 打包工具 |

`NanningAQ.spec` 要点：

- `Analysis(["app.py"], datas=[...])` 把 `assets/models`、`assets/data`、`样例_批量输入.csv`、`app.ico` 一并打入 `_internal/assets`；
- `hiddenimports` 用 `collect_submodules("sklearn") + collect_submodules("joblib")` 显式收集，因为程序只在运行时用 `joblib.load` 反序列化模型，PyInstaller 静态分析看不到这些依赖；
- `EXE(... exclude_binaries=True)` + `COLLECT(...)` 即 onedir 模式；`console=False` 隐藏控制台窗口；
- `excludes` 排除 matplotlib、IPython、jupyter、pandas.tests 等未使用的包，控制体积。

### 3.3 生成安装程序

先用绿色版验证：双击 `dist\NanningAQ\NanningAQ.exe`，应能正常启动并完成一次预测。

**方式 A：Inno Setup（推荐）**

1. 安装 Inno Setup 6（<https://jrsoftware.org/isdl.php>）。
2. 打开 `installer.iss`，按 F9 编译；或命令行：

```bat
"C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
```

产物：`installer_out\NanningAQ_Setup_1.0.0.exe`。

安装向导已实现两项要求：

- `DisableDirPage=no` → 允许用户选择安装位置（默认 `{autopf}\NanningAQ`）；
- `[Tasks]` 中 `desktopicon`（默认不勾选）→ 由用户决定是否创建桌面快捷方式；
- 附带开始菜单快捷方式、卸载程序、安装完成后可直接启动。

**方式 B：NSIS 3（备选，中文向导）**

1. 安装 NSIS 3（<https://nsis.sourceforge.io/Download>）。
2. 命令行执行：

```bat
makensis installer.nsi
```

产物同样是 `installer_out\NanningAQ_Setup_1.0.0.exe`，向导页顺序为：欢迎 → **选择安装目录** → **组件选择（主程序必需 / 创建桌面快捷方式可选）** → 安装 → 完成。

### 3.4 体积控制（安装包 < 100 MB）

- PyInstaller 产物为 onedir 目录（约 180–240 MB，未压缩），安装脚本均启用最高压缩：Inno Setup `Compression=lzma2/max` + `SolidCompression=yes`，NSIS `SetCompressor /SOLID lzma` + `SetCompressorDictSize 64`；
- 若压缩后仍超过 100 MB，按顺序尝试：①在 `NanningAQ.spec` 的 `excludes` 中追加 `scipy` 未用子模块与 `pandas.io.clipboard` 等；②安装 UPX 后把 `upx=True`、`upx_exclude` 保留给 `python3*.dll`、`vcruntime*.dll`；③把 `assets/data/model_dataset.csv` 换成只保留近两年的子集（体积可再降约 0.6 MB）；
- 最终以 `installer_out\NanningAQ_Setup_1.0.0.exe` 的实际大小为准，验收时截图记录。

### 3.5 安装后的文件位置

| 内容 | 路径 |
|---|---|
| 主程序 | `{安装目录}\NanningAQ.exe`（默认 `C:\Program Files\NanningAQ`） |
| 运行库与资源 | `{安装目录}\_internal\`（Python 运行时、pandas/sklearn/numpy、模型与数据） |
| 模型 | `{安装目录}\_internal\assets\models\stage3\` |
| 建模数据 | `{安装目录}\_internal\assets\data\` |
| **样例输入文件** | `{安装目录}\assets\样例_批量输入.csv`（同时在 `_internal\assets\样例_批量输入.csv` 有一份，供程序“载入样例”按钮读取） |

## 4. 源代码运行方式（不打包时）

```bat
py -3.12 -m venv .venv
call .venv\Scripts\activate.bat
pip install -r requirements-win.txt
python app.py
```

源码运行时 `core.asset()` 会自动回退到仓库根目录的 `models/`、`data/`，无需先执行 `prepare_assets.py`。

## 5. 使用说明（简述）

1. 「单日预测」：选择数据接入方式 → 填日期（`YYYY-MM-DD`）或录入观测 → 点“运行预测” → 查看 4 个指标卡、结果明细、健康建议与近 30 天趋势图；
2. 「批量预测」：导入 CSV（至少含 `date` 列）或点“载入样例”→ 表格逐行显示结果 → “导出结果”保存 CSV；
3. 「模型评估」：查看 2026 年测试集 O₃/PM2.5 指标与散点、时序图；
4. 「官方预测对照」：选择年份，查看官方半月预测/本模型/实测三方等级与命中率；
5. 「关于与说明」：模型卡片、数据来源与已知局限。
