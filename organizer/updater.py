from __future__ import annotations

import json
from pathlib import Path
import shutil

from organizer.utils import hash_file


APP_HOME = Path.home() / ".local" / "share" / "smart-organize"
STATE_FILE = APP_HOME / "install-state.json"


def load_install_state() -> dict:
    if not STATE_FILE.exists():
        return {}
    try:
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}


def save_install_state(state: dict) -> None:
    STATE_FILE.parent.mkdir(parents=True, exist_ok=True)
    STATE_FILE.write_text(json.dumps(state, indent=2), encoding="utf-8")


def runtime_root() -> Path:
    return Path(__file__).resolve().parent.parent


def source_update_available(current_root: Path) -> tuple[bool, Path | None]:
    state = load_install_state()
    source_root_value = state.get("source_root")
    if not source_root_value:
        return False, None

    source_root = Path(source_root_value).expanduser().resolve()
    current_root = current_root.resolve()
    source_main = source_root / "main.py"
    current_main = current_root / "main.py"

    if not source_main.exists() or not current_main.exists():
        return False, None
    if source_root == current_root:
        return False, None

    return hash_file(source_main) != hash_file(current_main), source_root


def sync_app_from_source(source_root: Path, install_root: Path | None = None) -> None:
    source_root = source_root.resolve()
    install_root = install_root.resolve() if install_root is not None else runtime_root()

    copy_targets = ["main.py", "smart-organize", "README.md", "organizer"]
    for name in copy_targets:
        source = source_root / name
        destination = install_root / name
        if not source.exists():
            continue
        if source.is_dir():
            if destination.exists():
                shutil.rmtree(destination)
            shutil.copytree(source, destination)
        else:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, destination)

    state = load_install_state()
    state.update(
        {
            "source_root": str(source_root),
            "install_root": str(install_root),
            "installed_main_hash": hash_file(install_root / "main.py"),
        }
    )
    save_install_state(state)
