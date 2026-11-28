from __future__ import annotations

from pathlib import Path


PROJECT_DIR = Path(__file__).resolve().parent


def config_dir(project_dir: Path | None = None) -> Path:
    root = project_dir or PROJECT_DIR
    return root / "config"


def state_dir(project_dir: Path | None = None) -> Path:
    root = project_dir or PROJECT_DIR
    return root / "state"


def log_dir(project_dir: Path | None = None) -> Path:
    root = project_dir or PROJECT_DIR
    return root / "logs"


def scripts_dir(project_dir: Path | None = None) -> Path:
    root = project_dir or PROJECT_DIR
    return root / "scripts"


def tests_dir(project_dir: Path | None = None) -> Path:
    root = project_dir or PROJECT_DIR
    return root / "tests"


def ensure_layout(project_dir: Path | None = None) -> None:
    for path in (
        config_dir(project_dir),
        state_dir(project_dir),
        log_dir(project_dir),
        scripts_dir(project_dir),
        tests_dir(project_dir),
    ):
        path.mkdir(parents=True, exist_ok=True)


def prefer_migrated_path(
    filename: str,
    target_dir: Path,
    project_dir: Path | None = None,
) -> Path:
    root = project_dir or PROJECT_DIR
    migrated = target_dir / filename
    legacy = root / filename
    if migrated.exists():
        return migrated
    if legacy.exists():
        return legacy
    return migrated
