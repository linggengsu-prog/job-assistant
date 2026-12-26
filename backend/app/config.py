from __future__ import annotations

from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(PROJECT_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "JOB ASSISTANT"
    app_version: str = "2.3.0-v23-recalibrate"
    app_host: str = "127.0.0.1"
    app_port: int = 8000

    # 云端作品集在线演示模式（默认关闭；设为 true 时自动隔离到 data_demo 并灌入全脱敏种子数据）
    demo_mode: bool = False

    data_dir: str = "./data"
    boss_bin: str = "boss.exe"
    boss_data_dir: str = ""

    openai_base_url: str = ""
    openai_api_key: str = ""
    fast_model: str = ""
    strong_model: str = ""

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    @property
    def data_path(self) -> Path:
        if self.demo_mode and self.data_dir.strip() == "./data":
            return (PROJECT_ROOT / "data_demo").resolve()
        raw = Path(self.data_dir)
        return raw if raw.is_absolute() else (PROJECT_ROOT / raw).resolve()

    @property
    def db_path(self) -> Path:
        return self.data_path / "job_assistant.db"

    @property
    def backup_dir(self) -> Path:
        return self.data_path / "backups"

    @property
    def resume_files_dir(self) -> Path:
        return self.data_path / "resume_files"

    @property
    def tailored_exports_dir(self) -> Path:
        return self.data_path / "tailored_exports"

    def ensure_dirs(self) -> None:
        self.data_path.mkdir(parents=True, exist_ok=True)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.resume_files_dir.mkdir(parents=True, exist_ok=True)
        self.tailored_exports_dir.mkdir(parents=True, exist_ok=True)


settings = Settings()
settings.ensure_dirs()
