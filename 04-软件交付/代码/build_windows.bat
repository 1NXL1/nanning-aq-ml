@echo off
chcp 65001 >nul
rem ============================================================
rem  南宁市空气质量次日预测与高值日识别系统 —— Windows 一键打包脚本
rem  在「04-软件交付\代码」目录下双击运行，或在该目录执行 build_windows.bat
rem  产物：dist\NanningAQ\NanningAQ.exe（onedir 目录模式，非单文件）
rem ============================================================
cd /d "%~dp0"

echo [1/5] 检查 Python 3.12 ...
where py >nul 2>nul
if %errorlevel%==0 (
    py -3.12 -c "import sys; print(sys.version)" >nul 2>nul
    if not %errorlevel%==0 (
        echo 未找到 Python 3.12，请先安装 https://www.python.org/downloads/release/python-31210/
        pause & exit /b 1
    )
) else (
    python -c "import sys; assert sys.version_info[:2]==(3,12), sys.version" || (
        echo 未找到 Python 3.12，请先安装并勾选 Add python.exe to PATH
        pause & exit /b 1
    )
)

echo [2/5] 创建并激活虚拟环境 .venv ...
if not exist ".venv\Scripts\python.exe" (
    py -3.12 -m venv .venv 2>nul || python -m venv .venv
)
call ".venv\Scripts\activate.bat"

echo [3/5] 安装依赖（版本锁定，保证与训练时的模型序列化版本一致） ...
python -m pip install --upgrade pip -q
pip install -r requirements-win.txt -q || (echo 依赖安装失败 & pause & exit /b 1)

echo [4/5] 复制模型与数据到 assets ...
python prepare_assets.py || (echo 资源复制失败 & pause & exit /b 1)

echo [5/5] PyInstaller 打包（onedir） ...
pyinstaller --clean --noconfirm NanningAQ.spec || (echo 打包失败 & pause & exit /b 1)

echo.
echo ============================================================
echo 打包完成： dist\NanningAQ\NanningAQ.exe
echo 下一步：用 Inno Setup 打开 installer.iss 编译安装程序（推荐），
echo         或执行 "C:\Program Files (x86)\Inno Setup 6\ISCC.exe" installer.iss
echo         也可改用 NSIS：makensis installer.nsi
echo ============================================================
pause
