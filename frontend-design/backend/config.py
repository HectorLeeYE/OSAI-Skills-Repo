"""Configuration and runtime settings management for OSAI Dashboard."""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

ObserverMode = Literal["deterministic", "openai_compat", "cli_runner", "antigravity"]


class RuntimeSettings(BaseModel):
    poll_interval_seconds: float = Field(default=1.5, ge=0.5, le=30.0)
    idle_threshold_minutes: int = Field(default=5, ge=1, le=120)
    loop_threshold_count: int = Field(default=4, ge=2, le=20)
    observer_mode: ObserverMode = "deterministic"
    observer_base_url: str = "https://api.deepseek.com/v1"
    observer_api_key: str = ""
    observer_model: str = "deepseek-chat"
    observer_cli_cmd: str = ""
    observer_auto_analyze: bool = False
    observer_debounce_seconds: int = Field(default=45, ge=10, le=600)


class PublicSettings(BaseModel):
    poll_interval_seconds: float
    idle_threshold_minutes: int
    loop_threshold_count: int
    observer_mode: ObserverMode
    observer_base_url: str
    observer_has_api_key: bool
    observer_model: str
    observer_cli_cmd: str
    observer_cli_readonly: bool = True
    observer_auto_analyze: bool
    observer_debounce_seconds: int


class SettingsUpdate(BaseModel):
    poll_interval_seconds: float | None = Field(default=None, ge=0.5, le=30.0)
    idle_threshold_minutes: int | None = Field(default=None, ge=1, le=120)
    loop_threshold_count: int | None = Field(default=None, ge=2, le=20)
    observer_mode: ObserverMode | None = None
    observer_base_url: str | None = None
    observer_api_key: str | None = None
    clear_observer_api_key: bool = False
    observer_model: str | None = None
    observer_auto_analyze: bool | None = None
    observer_debounce_seconds: int | None = Field(default=None, ge=10, le=600)


class AppPaths:
    def __init__(self, workspace_dir: Path, static_dir: Path) -> None:
        self.workspace_dir = workspace_dir
        self.static_dir = static_dir

    @property
    def dashboard_dir(self) -> Path:
        return self.workspace_dir / ".dashboard"

    @property
    def telemetry_dir(self) -> Path:
        return self.dashboard_dir / "telemetry"

    @property
    def inbox_dir(self) -> Path:
        return self.dashboard_dir / "inbox"

    @property
    def state_dir(self) -> Path:
        return self.dashboard_dir / "state"

    @property
    def targets_file(self) -> Path:
        return self.workspace_dir / "targets.txt"

    @property
    def settings_file(self) -> Path:
        return self.state_dir / "settings.json"


def load_initial_settings(paths: AppPaths) -> RuntimeSettings:
    mode_raw = os.getenv("OBSERVER_MODE", "deterministic").strip().lower()
    if mode_raw not in ("deterministic", "openai_compat", "cli_runner", "antigravity"):
        mode_raw = "deterministic"

    settings = RuntimeSettings(
        poll_interval_seconds=float(os.getenv("POLL_INTERVAL_SECONDS", "1.5")),
        idle_threshold_minutes=int(os.getenv("IDLE_THRESHOLD_MINUTES", "5")),
        loop_threshold_count=int(os.getenv("LOOP_THRESHOLD_COUNT", "4")),
        observer_mode=mode_raw,  # type: ignore[arg-type]
        observer_base_url=os.getenv("OBSERVER_BASE_URL", "https://api.deepseek.com/v1"),
        observer_api_key=os.getenv("OBSERVER_API_KEY", ""),
        observer_model=os.getenv("OBSERVER_MODEL", "deepseek-chat"),
        observer_cli_cmd=os.getenv("OBSERVER_CLI_CMD", ""),
    )

    if paths.settings_file.exists():
        try:
            saved = json.loads(paths.settings_file.read_text(encoding="utf-8"))
            if isinstance(saved, dict):
                merged = settings.model_dump()
                for key, val in saved.items():
                    if key in merged and val is not None:
                        if key in ("observer_api_key", "observer_cli_cmd"):
                            # Keep API key and CLI command strictly env/memory controlled
                            continue
                        merged[key] = val
                settings = RuntimeSettings(**merged)
        except Exception:  # noqa: BLE001
            pass

    return settings


def save_settings(paths: AppPaths, settings: RuntimeSettings) -> None:
    paths.state_dir.mkdir(parents=True, exist_ok=True)
    tmp = paths.settings_file.with_suffix(".json.tmp")
    # Never persist API keys or CLI commands to shared disk
    data = settings.model_dump()
    data["observer_api_key"] = ""
    data["observer_cli_cmd"] = ""
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(tmp, paths.settings_file)


def to_public_settings(settings: RuntimeSettings) -> PublicSettings:
    return PublicSettings(
        poll_interval_seconds=settings.poll_interval_seconds,
        idle_threshold_minutes=settings.idle_threshold_minutes,
        loop_threshold_count=settings.loop_threshold_count,
        observer_mode=settings.observer_mode,
        observer_base_url=settings.observer_base_url,
        observer_has_api_key=bool(settings.observer_api_key),
        observer_model=settings.observer_model,
        observer_cli_cmd=settings.observer_cli_cmd,
        observer_cli_readonly=True,
        observer_auto_analyze=settings.observer_auto_analyze,
        observer_debounce_seconds=settings.observer_debounce_seconds,
    )
