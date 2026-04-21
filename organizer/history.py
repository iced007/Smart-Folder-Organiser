from __future__ import annotations

import json
from pathlib import Path

from organizer.utils import CompletedAction


STATE_DIR_NAME = ".smart-organize"
LAST_RUN_FILE = "last-run.json"


def state_dir(root: Path) -> Path:
    return root / STATE_DIR_NAME


def history_path(root: Path) -> Path:
    return state_dir(root) / LAST_RUN_FILE


def save_last_run(root: Path, completed_actions: list[CompletedAction]) -> None:
    history_file = history_path(root)
    history_file.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "actions": [
            {
                "source": str(action.source),
                "destination": str(action.destination),
                "category": action.category,
                "reasons": list(action.reasons),
            }
            for action in completed_actions
        ]
    }
    history_file.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def load_last_run(root: Path) -> list[CompletedAction]:
    history_file = history_path(root)
    if not history_file.exists():
        return []

    payload = json.loads(history_file.read_text(encoding="utf-8"))
    actions = []
    for item in payload.get("actions", []):
        actions.append(
            CompletedAction(
                source=Path(item["source"]),
                destination=Path(item["destination"]),
                category=item.get("category", "Other"),
                reasons=tuple(item.get("reasons", [])),
            )
        )
    return actions


def clear_last_run(root: Path) -> None:
    history_file = history_path(root)
    if history_file.exists():
        history_file.unlink()
