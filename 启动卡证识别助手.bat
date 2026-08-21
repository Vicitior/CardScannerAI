@echo off
chcp 65001 >nul
title 卡证智能识别与自动排版助手

echo ====================================================
echo      正在启动【卡证智能识别与自动排版助手】...
echo ====================================================
echo.

cd /d "%~dp0"

:: 优先使用 Anaconda Python 完整环境
if exist "D:\anaconda\python.exe" (
    "D:\anaconda\python.exe" app.py
    goto end
)

:: 备用系统 Python
python app.py

:end
if errorlevel 1 (
    echo.
    echo ====================================================
    echo [启动提示] 遇到错误，按任意键查看详情...
    echo ====================================================
    pause
)
