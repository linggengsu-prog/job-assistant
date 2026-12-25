@echo off
chcp 65001 >nul
"%~dp0..\backend\.venv\Scripts\python.exe" "%~dp0stop_workbench.py"
pause
