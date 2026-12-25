from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parents[1]
PID_FILE = ROOT_DIR / "data" / "workbench.pid"


def main() -> None:
    stopped = []
    if PID_FILE.exists():
        raw = PID_FILE.read_text(encoding="utf-8").strip()
        if raw.isdigit():
            pid = int(raw)
            try:
                subprocess.run(
                    ["taskkill", "/F", "/T", "/PID", str(pid)],
                    capture_output=True,
                    check=False,
                )
                stopped.append(pid)
            except Exception:
                try:
                    os.kill(pid, signal.SIGTERM)
                    stopped.append(pid)
                except OSError:
                    pass
        PID_FILE.unlink(missing_ok=True)

    # 兜底清理仍占用 8000 端口的 uvicorn 进程
    try:
        ps = (
            "Get-NetTCPConnection -LocalPort 8000 -State Listen -ErrorAction SilentlyContinue "
            "| ForEach-Object { Stop-Process -Id $_.OwningProcess -Force -ErrorAction SilentlyContinue }"
        )
        subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, check=False)
    except Exception:
        pass

    print("工作台后台服务已停止。", f"(PID: {stopped})" if stopped else "")


if __name__ == "__main__":
    main()
