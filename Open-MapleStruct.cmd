@echo off
chcp 65001 >nul
rem MapleStruct: open the system builder on the demo session (local only, 127.0.0.1). The 08.1 workspace is at /classic.
rem Double-clicking again reuses the open workspace. Stop it with: python scripts\maplestruct.py design workspace stop examples\admin-demo\design-session
cd /d "%~dp0"
set "PY="
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=py -3"
if not defined PY python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>&1 && set "PY=python"
if not defined PY goto nopython
%PY% scripts\maplestruct.py design workspace open examples\admin-demo\design-session --focus
if errorlevel 1 pause
exit /b

:nopython
echo.
echo 需要先安装 Python 3.10 或更高版本。
echo 下载地址: https://www.python.org/downloads/
echo 安装时请勾选 "Add python.exe to PATH"，装好后再双击本文件。
echo.
echo Python 3.10 or newer is needed: https://www.python.org/downloads/
echo Tick "Add python.exe to PATH" while installing, then double-click this file again.
echo.
pause
exit /b 1
