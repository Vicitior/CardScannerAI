@echo off
chcp 65001 >nul
title 卡证一键快速处理 (拖拽即识别排版)

echo ====================================================
echo      卡证智能识别与自动排版 - 极速处理通道
echo ====================================================
echo.

cd /d "%~dp0"

if exist "D:\anaconda\python.exe" (
    "D:\anaconda\python.exe" fast_process.py %*
    goto end
)

python fast_process.py %*

:end
echo.
echo 处理完毕，按任意键退出...
pause >nul
