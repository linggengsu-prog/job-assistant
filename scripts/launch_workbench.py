from __future__ import annotations

import os
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
BACKEND_DIR = ROOT_DIR / "backend"
DATA_DIR = ROOT_DIR / "data"
PID_FILE = DATA_DIR / "workbench.pid"
LOG_FILE = DATA_DIR / "workbench.log"
APP_PROFILE_DIR = DATA_DIR / "workbench_chrome_app"
URL = "http://127.0.0.1:8000"
HEALTH_URL = f"{URL}/api/health"

CHROME_PATHS = [
    Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe"),
    Path(r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe"),
    Path(os.environ.get("LOCALAPPDATA", "")) / r"Google\Chrome\Application\chrome.exe",
    Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"),
    Path(r"C:\Program Files\Microsoft\Edge\Application\msedge.exe"),
]


def is_healthy(timeout: float = 1.5) -> bool:
    try:
        with urllib.request.urlopen(HEALTH_URL, timeout=timeout) as resp:
            return resp.status == 200
    except Exception:
        return False


def open_app_window() -> None:
    APP_PROFILE_DIR.mkdir(parents=True, exist_ok=True)
    for exe in CHROME_PATHS:
        if exe and exe.exists():
            subprocess.Popen(
                [
                    str(exe),
                    f"--app={URL}",
                    "--window-size=1380,880",
                    f"--user-data-dir={APP_PROFILE_DIR}",
                    "--no-proxy-server",
                    "--no-first-run",
                    "--no-default-browser-check",
                ],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                close_fds=True,
            )
            return
    webbrowser.open(URL)


def _open_when_ready() -> None:
    for _ in range(50):
        if is_healthy(timeout=1.0):
            open_app_window()
            return
        time.sleep(0.3)


def main() -> None:
    DATA_DIR.mkdir(parents=True, exist_ok=True)

    # 若服务已在线，仅弹出应用窗口并退出（支持幂等双击）
    if is_healthy():
        open_app_window()
        return

    # 关键：在 pythonw.exe 下 sys.stdout/stderr 为 None，必须重定向到日志文件，否则 uvicorn 报错退出
    log_handle = open(LOG_FILE, "a", encoding="utf-8", buffering=1)
    sys.stdout = log_handle
    sys.stderr = log_handle

    os.environ["PYTHONUTF8"] = "1"
    os.chdir(str(BACKEND_DIR))
    if str(BACKEND_DIR) not in sys.path:
        sys.path.insert(0, str(BACKEND_DIR))

    my_pid = str(os.getpid())
    PID_FILE.write_text(my_pid, encoding="utf-8")

    threading.Thread(target=_open_when_ready, daemon=True).start()

    try:
        import uvicorn

        uvicorn.run(
            "app.main:app",
            host="127.0.0.1",
            port=8000,
            use_colors=False,
            log_level="info",
        )
    except Exception as exc:
        log_handle.write(f"[server_fatal] {exc!r}\n")
        raise
    finally:
        try:
            if PID_FILE.exists() and PID_FILE.read_text(encoding="utf-8").strip() == my_pid:
                PID_FILE.unlink(missing_ok=True)
        except Exception:
            pass
        try:
            log_handle.flush()
            log_handle.close()
        except Exception:
            pass


if __name__ == "__main__":
    main()
