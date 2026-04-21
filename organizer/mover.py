from __future__ import annotations

from pathlib import Path

from organizer.utils import CompletedAction, PlannedAction, SummaryReport, safe_move


BLUE = "\033[34m"
GREEN = "\033[32m"
WHITE = "\033[37m"
RED = "\033[31m"
RESET = "\033[0m"


def format_plan(actions: list[PlannedAction], root: Path) -> str:
    if not actions:
        return "No changes are needed."

    lines = ["Planned changes:"]
    for action in actions:
        source = action.source.relative_to(root)
        destination = action.destination.relative_to(root)
        reason_text = ", ".join(action.reasons)
        lines.append(f"- {source} -> {destination} [{reason_text}]")
    return "\n".join(lines)


def format_duplicate_report(duplicate_groups: list) -> str:
    if not duplicate_groups:
        return ""

    lines = ["Duplicate files detected:"]
    for group in duplicate_groups:
        lines.append(f"- {group.original.name}")
        for duplicate in group.duplicates:
            lines.append(f"  duplicate: {duplicate.name}")
    return "\n".join(lines)


def execute_actions(actions: list[PlannedAction]) -> list[CompletedAction]:
    completed: list[CompletedAction] = []
    for action in actions:
        final_destination = safe_move(action.source, action.destination)
        completed.append(
            CompletedAction(
                source=action.source,
                destination=final_destination,
                category=action.category,
                reasons=action.reasons,
            )
        )
    return completed


def format_summary(summary: SummaryReport) -> str:
    lines = [
        "Summary:",
        f"- {BLUE}Renamed{RESET}: {summary.renamed}",
        f"- {GREEN}Grouped{RESET}: {summary.grouped}",
        f"- {WHITE}Skipped{RESET}: {summary.skipped}",
        f"- {RED}Flagged duplicates{RESET}: {summary.duplicates_flagged}",
    ]
    return "\n".join(lines)
