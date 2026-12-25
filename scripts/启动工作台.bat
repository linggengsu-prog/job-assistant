@echo off
chcp 65001 >nul
start "" "%~dp0..\backend\.venv\Scripts\pythonw.exe" "%~dp0launch_workbench.py"
