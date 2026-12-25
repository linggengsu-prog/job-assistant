from __future__ import annotations

import asyncio
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.adapters.boss_cli import (
    DEFAULT_CDP_URL,
    boss_adapter,
    is_cdp_available,
    read_risk_lock_state,
)
from app.config import PROJECT_ROOT, settings
from app.db import get_db
from app.errors import AppError
from app.models import AppSettings
from app.schemas import ok_response

router = APIRouter(tags=["boss"])

BOSS_LOGIN_URL = "https://www.zhipin.com/web/user/"

_BROWSER_CANDIDATES = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(os.environ.get("LOCALAPPDATA", "")) / r"Google\Chrome\Application\chrome.exe",
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def _extract_cdp_port(cdp_url: str) -> int:
    parsed = urllib.parse.urlparse((cdp_url or DEFAULT_CDP_URL).strip())
    if parsed.port and 1 <= parsed.port <= 65535:
        return parsed.port
    return 9222


def _launch_login_browser_sync(cdp_url: str) -> dict[str, Any]:
    if is_cdp_available(cdp_url):
        opened = _open_url_in_cdp_sync(cdp_url, BOSS_LOGIN_URL)
        return {
            "launched": opened,
            "mode": "existing_cdp",
            "login_url": BOSS_LOGIN_URL,
            "message": (
                "已在现有无代理 Chrome 窗口新开 BOSS 官方扫码登录页，请扫码完成后点击「同步登录态」"
                if opened
                else "检测到调试窗口在线但新建标签页失败，请直接访问下方官方登录链接扫码"
            ),
        }

    browser_exe = next((p for p in _BROWSER_CANDIDATES if p and p.is_file()), None)
    if browser_exe is None:
        return {
            "launched": False,
            "mode": "no_browser",
            "login_url": BOSS_LOGIN_URL,
            "message": "未检测到本机 Chrome 或 Edge，请手动打开官方登录链接扫码",
        }

    profile_dir = PROJECT_ROOT / "data" / "boss_chrome_profile"
    profile_dir.mkdir(parents=True, exist_ok=True)
    port = _extract_cdp_port(cdp_url)
    creationflags = (
        getattr(subprocess, "DETACHED_PROCESS", 0)
        | getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)
    )
    subprocess.Popen(
        [
            str(browser_exe),
            f"--remote-debugging-port={port}",
            f"--user-data-dir={profile_dir}",
            "--no-proxy-server",
            "--no-first-run",
            "--no-default-browser-check",
            BOSS_LOGIN_URL,
        ],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
        creationflags=creationflags,
    )
    return {
        "launched": True,
        "mode": "new_browser",
        "login_url": BOSS_LOGIN_URL,
        "message": "已弹出无代理专用扫码登录窗口（已绕开本机代理，避免卡在加载中）。扫码登录后回到主页点击「扫码完成 · 同步登录态」。",
    }


class BossOpenUrlRequest(BaseModel):
    url: str = Field(min_length=10, max_length=500)


def _open_url_in_cdp_sync(cdp_url: str, target_url: str) -> bool:
    base = (cdp_url or DEFAULT_CDP_URL).strip().rstrip("/")
    encoded = urllib.parse.quote(target_url, safe="")
    endpoint = f"{base}/json/new?{encoded}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    for method in ("PUT", "GET"):
        req = urllib.request.Request(endpoint, method=method)
        try:
            with opener.open(req, timeout=2.0) as resp:
                if getattr(resp, "status", 200) in (200, 201):
                    return True
        except urllib.error.HTTPError as exc:
            if exc.code == 405 and method == "PUT":
                continue
            return False
        except (urllib.error.URLError, TimeoutError, OSError):
            return False
    return False


@router.post("/boss/open-url")
async def open_boss_url(
    payload: BossOpenUrlRequest, db: Session = Depends(get_db)
) -> dict[str, Any]:
    clean_url = payload.url.strip()
    if not clean_url.startswith("https://www.zhipin.com/"):
        raise AppError(
            400,
            "INVALID_BOSS_URL",
            "仅允许打开 https://www.zhipin.com/ 域名下的官方职位页面",
        )
    app_settings = db.get(AppSettings, 1)
    cdp_url = (
        app_settings.cdp_url.strip()
        if app_settings and app_settings.cdp_url
        else DEFAULT_CDP_URL
    )
    cdp_ready = await asyncio.to_thread(is_cdp_available, cdp_url)
    if not cdp_ready:
        return ok_response(
            {
                "opened_in_cdp": False,
                "url": clean_url,
                "message": "CDP Chrome 未开启，已改为普通浏览器打开",
            }
        )
    opened = await asyncio.to_thread(_open_url_in_cdp_sync, cdp_url, clean_url)
    return ok_response(
        {
            "opened_in_cdp": opened,
            "url": clean_url,
            "message": (
                "已在已登录 BOSS 的 Chrome 窗口中打开新标签页，可直接查看并复制完整 JD"
                if opened
                else "CDP 标签页打开失败，已改为普通浏览器打开"
            ),
        }
    )


@router.post("/boss/launch-login-browser")
async def launch_boss_login_browser(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if settings.demo_mode:
        raise AppError(
            400,
            "DEMO_MODE_LOCAL_ONLY",
            "当前为云端在线演示模式，BOSS 扫码登录窗口仅支持在本地 Windows 桌面工作台运行。",
        )
    app_settings = db.get(AppSettings, 1)
    cdp_url = (
        app_settings.cdp_url.strip()
        if app_settings and app_settings.cdp_url
        else DEFAULT_CDP_URL
    )
    result = await asyncio.to_thread(_launch_login_browser_sync, cdp_url)
    return ok_response(result)


@router.post("/boss/sync-cdp-login")
async def sync_boss_cdp_login(
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if settings.demo_mode:
        raise AppError(
            400,
            "DEMO_MODE_LOCAL_ONLY",
            "当前为云端在线演示模式，同步 BOSS 登录态仅支持在本地桌面工作台运行。",
        )
    app_settings = db.get(AppSettings, 1)
    cdp_url = (
        app_settings.cdp_url.strip()
        if app_settings and app_settings.cdp_url
        else DEFAULT_CDP_URL
    )
    res = await boss_adapter.login_cdp(cdp_url=cdp_url, timeout=30)
    if not res.ok:
        status_code = 409 if res.error_code == "CDP_CHROME_NOT_OPEN" else 502
        raise AppError(
            status_code=status_code,
            code=res.error_code or "CDP_LOGIN_SYNC_FAILED",
            message=res.error_message or "未能从 Chrome 窗口同步 BOSS 登录态，请确认已完成扫码",
            details={"recovery_action": res.recovery_action},
        )
    return ok_response(
        {
            "synced": True,
            "login_url": BOSS_LOGIN_URL,
            "message": "BOSS 官方登录态已通过 CDP 安全同步并加密保存！",
        }
    )


@router.get("/boss/status")
async def get_boss_status(
    live: bool = Query(default=False, description="是否执行一次只读在线验证"),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if settings.demo_mode:
        return ok_response(
            {
                "connected": False,
                "auth_state": "demo_sandbox",
                "summary": "云端演示沙盒模式（真实 BOSS 抓岗仅限本地桌面版）",
                "error_code": None,
                "message": "当前运行在全脱敏在线 Demo 沙盒中，可自由体验多画像切换、图表分析、简历 Diff、Word/PDF 导出与模拟投递闭环。",
                "recovery_action": None,
                "checks": [],
                "live_checked": False,
                "risk_lock": {
                    "risk_locked": False,
                    "locked_at": None,
                    "reason": None,
                    "platform_code": None,
                    "unlock_command": "",
                },
                "cdp_available": False,
                "cdp_url": "",
                "detail_cooldown_remaining": 0,
            }
        )
    app_settings = db.get(AppSettings, 1)
    cdp_url = (
        app_settings.cdp_url.strip()
        if app_settings and app_settings.cdp_url
        else DEFAULT_CDP_URL
    )
    risk_lock, cdp_available, res = await asyncio.gather(
        asyncio.to_thread(read_risk_lock_state),
        asyncio.to_thread(is_cdp_available, cdp_url),
        boss_adapter.status(live=live),
    )
    data_dict = res.data if isinstance(res.data, dict) else {}
    auth_health = (
        data_dict.get("auth_health")
        if isinstance(data_dict.get("auth_health"), dict)
        else res.hints.get("auth_health")
        if isinstance(res.hints.get("auth_health"), dict)
        else {}
    )
    checks_raw = data_dict.get("checks") or res.hints.get("checks")
    checks = (
        [
            {
                "name": str(c.get("name", "")),
                "status": str(c.get("status", "")),
                "detail": str(c.get("detail", "")),
            }
            for c in checks_raw
            if isinstance(c, dict)
        ]
        if isinstance(checks_raw, list)
        else []
    )
    return ok_response(
        {
            "connected": res.ok,
            "auth_state": str(auth_health.get("auth_state") or ("ok" if res.ok else "unknown")),
            "summary": str(auth_health.get("summary") or ("healthy" if res.ok else "unavailable")),
            "error_code": res.error_code,
            "message": res.error_message or ("BOSS 直聘登录态可用" if res.ok else ""),
            "recovery_action": res.recovery_action,
            "checks": checks,
            "live_checked": live,
            "risk_lock": risk_lock,
            "cdp_available": cdp_available,
            "cdp_url": cdp_url,
            "detail_cooldown_remaining": boss_adapter.check_detail_cooldown(),
        }
    )
