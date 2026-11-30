@echo off
chcp 65001 >nul 2>&1
title 存量设计蒸馏
REM 双击运行：按提示填输入、输出目录即可。脚本在本文件旁边（随 skill 全局安装）。

REM 找 Python（先试 python，再试 py launcher）
python --version >nul 2>&1
if not errorlevel 1 goto run_python

py -3 --version >nul 2>&1
if not errorlevel 1 goto run_py3

echo.
echo ==========================================
echo   未找到 Python 3.10+
echo ==========================================
echo.
echo   请安装: winget install Python.Python.3.12
echo   或 https://www.python.org/downloads/
echo   安装时勾选 "Add Python to PATH"
echo.
pause
exit /b 1

:run_python
python "%~dp0scripts\distill.py" --ask
goto finish

:run_py3
py -3 "%~dp0scripts\distill.py" --ask

:finish
REM 跑完后窗口留着看总结
pause
