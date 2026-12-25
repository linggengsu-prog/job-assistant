# AI 智能求职管理系统 · Windows 一键启动脚本 (PowerShell 5.1 兼容)
$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $PSScriptRoot
$BackendDir = Join-Path $RootDir "backend"
$FrontendDir = Join-Path $RootDir "frontend"
$VenvPython = Join-Path $BackendDir ".venv\Scripts\python.exe"
$NodeModules = Join-Path $FrontendDir "node_modules"

if (-not (Test-Path $VenvPython)) {
    Write-Host "[错误] 未找到后端虚拟环境: $VenvPython" -ForegroundColor Red
    Write-Host "请先运行: python -m venv backend\.venv; backend\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt" -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path $NodeModules)) {
    Write-Host "[错误] 未找到前端依赖目录: $NodeModules" -ForegroundColor Red
    Write-Host "请先运行: cd frontend; npm.cmd install" -ForegroundColor Yellow
    exit 1
}

Write-Host "=== 启动 JOB ASSISTANT (V1.0 本地工作台) ===" -ForegroundColor Cyan

$BackendCmd = "Set-Location '$BackendDir'; `$env:PYTHONUTF8='1'; & '$VenvPython' -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload"
$FrontendCmd = "Set-Location '$FrontendDir'; npm.cmd run dev"

Start-Process powershell -ArgumentList "-NoExit", "-Command", $BackendCmd
Start-Process powershell -ArgumentList "-NoExit", "-Command", $FrontendCmd

Write-Host ""
Write-Host "后端 API: http://127.0.0.1:8000" -ForegroundColor Green
Write-Host "健康检查: http://127.0.0.1:8000/api/health" -ForegroundColor Green
Write-Host "前端界面: http://localhost:5173" -ForegroundColor Green
Write-Host ""
Write-Host "提示：两个服务已在独立窗口启动，关闭对应窗口即可停止。" -ForegroundColor Gray
