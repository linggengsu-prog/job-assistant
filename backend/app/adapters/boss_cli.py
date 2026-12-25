from __future__ import annotations

import asyncio
import json
import os
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any

from app.config import settings

DETAIL_COOLDOWN_SEC = 30
GREET_COOLDOWN_SEC = 15
DEFAULT_CDP_URL = "http://127.0.0.1:9222"


def get_boss_data_dir() -> Path:
    configured = settings.boss_data_dir.strip()
    return Path(configured) if configured else (Path.home() / ".boss-agent")


def read_risk_lock_state() -> dict[str, Any]:
    """只读读取 boss-agent-cli 环境风险锁文件（绝不修改或删除）。"""
    data_dir = get_boss_data_dir()
    lock_path = data_dir / "cdp_risk_lock.json"
    unlock_command = (
        f"$env:PYTHONUTF8='1'; boss --data-dir '{data_dir}' clean --risk-lock"
    )
    if not lock_path.is_file():
        return {
            "risk_locked": False,
            "locked_at": None,
            "reason": None,
            "platform_code": None,
            "unlock_command": unlock_command,
        }
    try:
        raw = json.loads(lock_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, json.JSONDecodeError):
        return {
            "risk_locked": True,
            "locked_at": None,
            "reason": "LOCK_FILE_UNREADABLE",
            "platform_code": None,
            "unlock_command": unlock_command,
        }
    if not isinstance(raw, dict):
        return {
            "risk_locked": True,
            "locked_at": None,
            "reason": "LOCK_FILE_INVALID",
            "platform_code": None,
            "unlock_command": unlock_command,
        }
    locked_at_raw = raw.get("locked_at")
    locked_at_str: str | None = None
    if isinstance(locked_at_raw, (int, float)):
        try:
            locked_at_str = datetime.fromtimestamp(locked_at_raw).strftime(
                "%Y-%m-%d %H:%M:%S"
            )
        except (OSError, OverflowError, ValueError):
            locked_at_str = str(locked_at_raw)
    elif isinstance(locked_at_raw, str) and locked_at_raw.strip():
        locked_at_str = locked_at_raw.strip()

    return {
        "risk_locked": True,
        "locked_at": locked_at_str,
        "reason": str(raw.get("reason") or "ENVIRONMENT_RISK"),
        "platform_code": raw.get("platform_code"),
        "unlock_command": unlock_command,
    }


def is_cdp_available(cdp_url: str = DEFAULT_CDP_URL) -> bool:
    """直连检测本机 Chrome CDP 调试端口是否存活（绕过系统代理，超时 0.8s）。"""
    base = (cdp_url or DEFAULT_CDP_URL).strip().rstrip("/")
    if not base.startswith(("http://", "https://")):
        return False
    url = f"{base}/json/version"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    req = urllib.request.Request(url, method="GET")
    try:
        with opener.open(req, timeout=0.8) as resp:
            if getattr(resp, "status", 200) != 200:
                return False
            body = resp.read(2048).decode("utf-8", errors="ignore")
            return "webSocketDebuggerUrl" in body or "Browser" in body
    except (urllib.error.URLError, TimeoutError, OSError, ValueError):
        return False


def resolve_boss_bin() -> str | None:
    found = shutil.which(settings.boss_bin)
    if found:
        return found
    fallback = Path.home() / ".local" / "bin" / "boss.exe"
    if fallback.is_file():
        return str(fallback)
    return None

BLOCKING_ERROR_CODES = {
    "AUTH_REQUIRED",
    "RISK_CONTROL",
    "CAPTCHA_REQUIRED",
    "RATE_LIMITED",
    "ANTI_BOT",
    "LOGIN_REQUIRED",
    "SESSION_EXPIRED",
}


def is_blocking_error(code: str | None) -> bool:
    if not code:
        return False
    upper = code.upper()
    return upper in BLOCKING_ERROR_CODES or any(
        kw in upper for kw in ("AUTH", "RISK", "CAPTCHA", "LIMIT", "LOGIN", "SESSION")
    )


@dataclass
class BossCliResult:
    ok: bool
    command: str = ""
    data: Any = None
    pagination: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None
    recovery_action: str | None = None
    hints: dict[str, Any] = field(default_factory=dict)
    raw: dict[str, Any] = field(default_factory=dict)


def _extract_json_envelope(stdout: str) -> dict[str, Any] | None:
    text = stdout.strip()
    if not text:
        return None
    try:
        parsed = json.loads(text)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    # 若前置有非 JSON 日志行，尝试从末尾查找完整 JSON 对象
    for line in reversed(text.splitlines()):
        stripped = line.strip()
        if not stripped.startswith("{"):
            continue
        try:
            parsed = json.loads(stripped)
            if isinstance(parsed, dict) and "ok" in parsed:
                return parsed
        except json.JSONDecodeError:
            continue
    return None


class BossCliAdapter:
    """进程隔离的 boss-agent-cli 异步子进程适配器。

    设计原则：
    - 使用 asyncio.to_thread + subprocess.run（避免 Windows SelectorEventLoop 不支持异步子进程）；
    - 全局 asyncio.Lock 串行化所有外部调用，降低风控风险；
    - 强制注入 PYTHONUTF8=1 规避 Windows 中文编码乱码；
    - 绝不读取、解密或返回 Cookie / Token 等敏感凭据。
    """

    def __init__(self) -> None:
        self._lock = asyncio.Lock()
        self._last_detail_call_ts: float = 0.0
        self._last_greet_call_ts: float = 0.0

    def check_detail_cooldown(self) -> int:
        if self._last_detail_call_ts <= 0:
            return 0
        elapsed = time.monotonic() - self._last_detail_call_ts
        remaining = int(DETAIL_COOLDOWN_SEC - elapsed + 0.999)
        return max(0, remaining)

    def mark_detail_called(self) -> None:
        self._last_detail_call_ts = time.monotonic()

    def check_greet_cooldown(self) -> int:
        if self._last_greet_call_ts <= 0:
            return 0
        elapsed = time.monotonic() - self._last_greet_call_ts
        remaining = int(GREET_COOLDOWN_SEC - elapsed + 0.999)
        return max(0, remaining)

    def mark_greet_called(self) -> None:
        self._last_greet_call_ts = time.monotonic()

    def _resolve_bin(self) -> str | None:
        return resolve_boss_bin()

    def _build_cmd(
        self,
        boss_path: str,
        subcmd_args: list[str],
        delay_range: tuple[int, int] | None = None,
        extra_global_args: list[str] | None = None,
    ) -> list[str]:
        cmd = [boss_path, "--json"]
        if settings.boss_data_dir.strip():
            cmd.extend(["--data-dir", settings.boss_data_dir.strip()])
        if extra_global_args:
            cmd.extend(extra_global_args)
        if delay_range is not None:
            d_min, d_max = max(1, delay_range[0]), max(1, delay_range[1])
            if d_min > d_max:
                d_min, d_max = d_max, d_min
            cmd.extend(["--delay", f"{d_min}-{d_max}"])
        cmd.extend(subcmd_args)
        return cmd

    def _exec_sync(self, cmd: list[str], timeout: int) -> BossCliResult:
        env = dict(os.environ)
        env["PYTHONUTF8"] = "1"
        # 移除代理环境变量，避免本机代理（如 127.0.0.1:17890）导致 zhipin.com SSL 握手超时
        for proxy_key in (
            "HTTP_PROXY",
            "HTTPS_PROXY",
            "ALL_PROXY",
            "http_proxy",
            "https_proxy",
            "all_proxy",
        ):
            env.pop(proxy_key, None)
        env["NO_PROXY"] = "localhost,127.0.0.1,::1,zhipin.com,.zhipin.com"
        try:
            proc = subprocess.run(
                cmd,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                env=env,
                timeout=timeout,
                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
            )
        except subprocess.TimeoutExpired:
            return BossCliResult(
                ok=False,
                command=" ".join(cmd[2:4]),
                error_code="CLI_TIMEOUT",
                error_message=f"boss CLI 调用超时（超过 {timeout} 秒）",
                recovery_action="请稍后重试或降低单次查询页数",
            )
        except OSError as exc:
            return BossCliResult(
                ok=False,
                error_code="CLI_EXEC_ERROR",
                error_message=f"无法执行 boss CLI：{exc}",
            )

        envelope = _extract_json_envelope(proc.stdout or "")
        if envelope is None:
            stderr_snippet = (proc.stderr or "").strip()[:300]
            return BossCliResult(
                ok=False,
                error_code="CLI_INVALID_JSON",
                error_message=(
                    f"boss CLI 返回非预期格式（exit={proc.returncode}）"
                    + (f"：{stderr_snippet}" if stderr_snippet else "")
                ),
            )

        err = envelope.get("error") if isinstance(envelope.get("error"), dict) else {}
        hints = envelope.get("hints") if isinstance(envelope.get("hints"), dict) else {}
        pagination = (
            envelope.get("pagination")
            if isinstance(envelope.get("pagination"), dict)
            else None
        )
        ok = bool(envelope.get("ok"))
        return BossCliResult(
            ok=ok,
            command=str(envelope.get("command") or ""),
            data=envelope.get("data"),
            pagination=pagination,
            error_code=str(err.get("code")) if err.get("code") else None,
            error_message=str(err.get("message")) if err.get("message") else None,
            recovery_action=str(err.get("recovery_action"))
            if err.get("recovery_action")
            else None,
            hints=hints,
            raw=envelope,
        )

    async def _run(
        self,
        subcmd_args: list[str],
        delay_range: tuple[int, int] | None = None,
        extra_global_args: list[str] | None = None,
        timeout: int = 90,
    ) -> BossCliResult:
        boss_path = self._resolve_bin()
        if not boss_path:
            return BossCliResult(
                ok=False,
                error_code="BOSS_CLI_NOT_FOUND",
                error_message=f"未检测到 {settings.boss_bin}，请确认已安装 boss-agent-cli 并加入 PATH",
                recovery_action="确认 C:\\Users\\Administrator\\.local\\bin\\boss.exe 可用",
            )
        cmd = self._build_cmd(
            boss_path,
            subcmd_args,
            delay_range=delay_range,
            extra_global_args=extra_global_args,
        )
        async with self._lock:
            return await asyncio.to_thread(self._exec_sync, cmd, timeout)

    async def status(self, live: bool = False) -> BossCliResult:
        args = ["status"]
        if live:
            args.append("--live")
        return await self._run(args, timeout=30 if live else 20)

    async def login_cdp(
        self, cdp_url: str = DEFAULT_CDP_URL, timeout: int = 30
    ) -> BossCliResult:
        clean_cdp_url = (cdp_url or DEFAULT_CDP_URL).strip().rstrip("/")
        cdp_ready = await asyncio.to_thread(is_cdp_available, clean_cdp_url)
        if not cdp_ready:
            return BossCliResult(
                ok=False,
                error_code="CDP_CHROME_NOT_OPEN",
                error_message=f"未检测到已开启 CDP 调试端口的浏览器（{clean_cdp_url}）",
                recovery_action="请先点击「打开无代理扫码登录窗口」，在弹出的浏览器中扫码登录 BOSS 后再点同步。",
            )
        safe_timeout = max(10, min(120, int(timeout)))
        return await self._run(
            ["login", "--cdp", "--timeout", str(safe_timeout)],
            extra_global_args=["--cdp-url", clean_cdp_url],
            timeout=safe_timeout + 20,
        )

    async def search(
        self,
        query: str,
        *,
        city: str = "",
        salary: str = "",
        experience: str = "",
        education: str = "",
        industry: str = "",
        scale: str = "",
        stage: str = "",
        job_type: str = "",
        welfare: str = "",
        active: str = "",
        page: int = 1,
        no_cache: bool = False,
        delay_range: tuple[int, int] | None = None,
    ) -> BossCliResult:
        args = ["search", query]
        opt_map = [
            ("--city", city),
            ("--salary", salary),
            ("--experience", experience),
            ("--education", education),
            ("--industry", industry),
            ("--scale", scale),
            ("--stage", stage),
            ("--job-type", job_type),
            ("--welfare", welfare),
            ("--active", active),
        ]
        for flag, val in opt_map:
            if val and val.strip():
                args.extend([flag, val.strip()])
        args.extend(["--page", str(max(1, page))])
        if no_cache:
            args.append("--no-cache")
        return await self._run(args, delay_range=delay_range, timeout=120)

    async def recommend(
        self,
        *,
        page: int = 1,
        delay_range: tuple[int, int] | None = None,
    ) -> BossCliResult:
        args = ["recommend", "--page", str(max(1, page))]
        return await self._run(args, delay_range=delay_range, timeout=90)

    async def detail(
        self,
        security_id: str,
        *,
        job_id: str = "",
        lid: str = "",
        delay_range: tuple[int, int] | None = None,
        prefer_cdp: bool = True,
        cdp_url: str = DEFAULT_CDP_URL,
    ) -> BossCliResult:
        clean_cdp_url = (cdp_url or DEFAULT_CDP_URL).strip().rstrip("/")
        cdp_ready = await asyncio.to_thread(is_cdp_available, clean_cdp_url)
        extra_global_args: list[str] | None = None
        use_bare_job_id = True

        if prefer_cdp:
            if not cdp_ready:
                return BossCliResult(
                    ok=False,
                    error_code="CDP_CHROME_NOT_OPEN",
                    error_message=(
                        f"未检测到已开启 CDP 调试端口的 Chrome（{clean_cdp_url}）。"
                        "为防止裸 HTTP 请求再次触发 code 37 风控，本次已拦截自动拉取。"
                    ),
                    recovery_action=(
                        "建议直接使用抽屉「完整 JD」中的零风控 Ctrl+A→Ctrl+C 整页粘贴导入，"
                        "或在已启动带远程调试端口的 Chrome 中登录后再重试。"
                    ),
                )
            extra_global_args = [
                "--cdp-url",
                clean_cdp_url,
                "--browser-source",
                "existing-browser",
            ]
            # 复用真实 Chrome 时禁止强制走裸 httpx --job-id 快路径
            use_bare_job_id = False
        elif cdp_ready:
            extra_global_args = [
                "--cdp-url",
                clean_cdp_url,
                "--browser-source",
                "existing-browser",
            ]
            use_bare_job_id = False

        args = ["detail", security_id]
        if use_bare_job_id and job_id and job_id.strip():
            args.extend(["--job-id", job_id.strip()])
        if lid and lid.strip():
            args.extend(["--lid", lid.strip()])

        self.mark_detail_called()
        return await self._run(
            args,
            delay_range=delay_range,
            extra_global_args=extra_global_args,
            timeout=90,
        )

    async def greet(
        self,
        security_id: str,
        job_id: str,
        *,
        message: str = "",
        prefer_cdp: bool = True,
        cdp_url: str = DEFAULT_CDP_URL,
    ) -> BossCliResult:
        """向指定 BOSS 招聘者发送人工确认后的定制打招呼消息（含风控锁拦截与冷却保护）。"""
        lock_state = read_risk_lock_state()
        if lock_state.get("risk_locked"):
            return BossCliResult(
                ok=False,
                error_code="RISK_LOCKED",
                error_message="检测到 BOSS 环境风险锁未解除，已拦截本次打招呼请求。",
                recovery_action=str(lock_state.get("unlock_command") or ""),
            )

        remaining = self.check_greet_cooldown()
        if remaining > 0:
            return BossCliResult(
                ok=False,
                error_code="GREET_COOLDOWN",
                error_message=f"为防止高频风控，请等待 {remaining} 秒后再发送下一条打招呼。",
            )

        clean_cdp_url = (cdp_url or DEFAULT_CDP_URL).strip().rstrip("/")
        cdp_ready = await asyncio.to_thread(is_cdp_available, clean_cdp_url)
        extra_global_args: list[str] | None = None
        if cdp_ready and prefer_cdp:
            extra_global_args = [
                "--cdp-url",
                clean_cdp_url,
                "--browser-source",
                "existing-browser",
            ]

        clean_msg = (message or "").strip()
        if clean_msg:
            args = ["greet", security_id, job_id, "--message", clean_msg]
        else:
            args = ["apply", security_id, job_id]

        self.mark_greet_called()
        return await self._run(
            args,
            extra_global_args=extra_global_args,
            timeout=60,
        )


boss_adapter = BossCliAdapter()
