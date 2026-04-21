#!/usr/bin/env python3

from __future__ import annotations

import argparse
from pathlib import Path
import sys

from organizer.history import clear_last_run, load_last_run, save_last_run
from organizer.mover import execute_actions, format_duplicate_report, format_plan, format_summary
from organizer.rules import plan_actions
from organizer.scanner import scan_directory
from organizer.updater import runtime_root, source_update_available, sync_installed_app
from organizer.utils import SummaryReport, safe_move


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Safely organize files into category folders.")
    parser.add_argument(
        "directory",
        nargs="?",
        default=None,
        help="Directory to organize. Defaults to the current working directory.",
    )
    parser.add_argument(
        "--group-similar",
        choices=("ask", "yes", "no"),
        default="ask",
        help="Whether to create folders for similar files.",
    )
    parser.add_argument(
        "--yes",
        action="store_true",
        help="Approve prompts automatically after showing the dry run.",
    )
    parser.add_argument(
        "--duplicate-mode",
        choices=("ask", "keep", "group"),
        default="ask",
        help="How to handle exact duplicate files.",
    )
    parser.add_argument(
        "--ignore",
        action="append",
        default=[],
        help="Glob pattern or path name to skip. Can be passed multiple times.",
    )
    parser.add_argument(
        "--undo",
        action="store_true",
        help="Undo the last organize run for the target directory.",
    )
    parser.add_argument(
        "--update",
        action="store_true",
        help="Check for a newer app version from the tracked source and update now.",
    )
    return parser.parse_args()


def ask_yes_no(question: str, default: bool = False) -> bool:
    prompt = " [Y/n]: "
    answer = input(question + prompt).strip().lower()
    if not answer:
        return default
    return answer in {"y", "yes"}


def resolve_grouping_choice(setting: str, auto_yes: bool) -> bool:
    if setting == "yes":
        return True
    if setting == "no":
        return False
    if auto_yes:
        return True
    return ask_yes_no("Would you like to create folders for similar files and group them together?")


def resolve_duplicate_mode(setting: str, auto_yes: bool, duplicate_count: int) -> str:
    if duplicate_count == 0:
        return "keep"
    if setting in {"keep", "group"}:
        return setting
    if auto_yes:
        return "keep"

    should_group = ask_yes_no(
        f"Found {duplicate_count} duplicate file(s). Would you like to group duplicates into a separate Duplicates folder?"
    )
    return "group" if should_group else "keep"


def maybe_update_app(auto_yes: bool, force_check: bool = False) -> bool:
    current_root = runtime_root()
    update_available, source_root = source_update_available(current_root)
    if source_root is None:
        if force_check:
            print("No tracked source is configured for updates.")
        return False
    if not update_available:
        if force_check:
            print("smart-organize is already up to date.")
        return False

    should_update = auto_yes or ask_yes_no(
        f"An updated app source was found at {source_root}. Would you like to update smart-organize now?"
    )
    if not should_update:
        return False

    if not sync_installed_app(current_root):
        return False
    print("smart-organize was updated from the latest available source.")
    return True


def undo_last_run(root: Path) -> int:
    actions = load_last_run(root)
    if not actions:
        print("No previous organize run was found to undo.")
        return 0

    restored = 0
    skipped = 0
    for action in reversed(actions):
        if not action.destination.exists():
            skipped += 1
            continue
        safe_move(action.destination, action.source)
        restored += 1

    clear_last_run(root)
    print(f"Restored {restored} change(s).")
    print(format_summary(SummaryReport(skipped=skipped)))
    return 0


def main() -> int:
    args = parse_args()
    if args.update:
        maybe_update_app(args.yes, force_check=True)
        return 0

    maybe_update_app(args.yes)
    target_directory = args.directory if args.directory is not None else Path.cwd()
    root = Path(target_directory).expanduser().resolve()

    if not root.exists() or not root.is_dir():
        print(f"Directory not found: {root}", file=sys.stderr)
        return 1

    if args.undo:
        return undo_last_run(root)

    scan_result = scan_directory(root, ignore_patterns=tuple(args.ignore))
    files = scan_result.files
    if not files:
        print("No files found to organize.")
        print(format_summary(SummaryReport(skipped=len(scan_result.skipped_paths))))
        return 0

    create_category_folders = resolve_grouping_choice(args.group_similar, args.yes)
    initial_duplicate_count = sum(1 for file_info in files if file_info.content_hash)  # non-blocking scan marker
    del initial_duplicate_count
    actions, duplicate_groups, summary = plan_actions(
        files,
        root,
        create_category_folders=create_category_folders,
        duplicate_mode="keep",
    )
    duplicate_mode = resolve_duplicate_mode(
        args.duplicate_mode,
        args.yes,
        sum(len(group.duplicates) for group in duplicate_groups),
    )
    actions, duplicate_groups, summary = plan_actions(
        files,
        root,
        create_category_folders=create_category_folders,
        duplicate_mode=duplicate_mode,
    )
    summary = SummaryReport(
        renamed=summary.renamed,
        grouped=summary.grouped,
        skipped=len(scan_result.skipped_paths),
        duplicates_flagged=summary.duplicates_flagged,
    )

    print(format_plan(actions, root))
    duplicate_report = format_duplicate_report(duplicate_groups)
    if duplicate_report:
        print(duplicate_report)
    print(format_summary(summary))
    if not actions:
        return 0

    approved = args.yes or ask_yes_no("Apply these changes now?")
    if not approved:
        print("Dry run only. No files were moved.")
        return 0

    completed = execute_actions(actions)
    save_last_run(root, completed)
    print(f"Completed {len(completed)} change(s) safely.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
