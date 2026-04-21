from __future__ import annotations

from fnmatch import fnmatch
from pathlib import Path

from organizer.rules import DEFAULT_CATEGORIES, categorize_file, detect_kind, derive_related_key, extract_text_preview
from organizer.utils import FileInfo, ScanResult, hash_file


def scan_directory(directory: Path, ignore_patterns: tuple[str, ...] = ()) -> ScanResult:
    file_infos: list[FileInfo] = []
    skipped_paths: list[Path] = []
    excluded_roots = discover_excluded_roots(directory)
    excluded_files = discover_excluded_files(directory)

    for path in sorted(directory.rglob("*")):
        if not path.is_file():
            continue
        if any(excluded == path or excluded in path.parents for excluded in excluded_roots):
            continue
        if path.resolve() in excluded_files:
            continue
        if should_ignore(path, directory, ignore_patterns):
            skipped_paths.append(path)
            continue

        extension = path.suffix.lower()
        kind = detect_kind(path)
        category = categorize_file(path, DEFAULT_CATEGORIES)
        text_preview = extract_text_preview(path, kind)
        file_infos.append(
            FileInfo(
                path=path,
                extension=extension,
                kind=kind,
                category=category,
                text_preview=text_preview,
                content_hash=hash_file(path),
                related_key=derive_related_key(path, text_preview),
            )
        )

    return ScanResult(files=file_infos, skipped_paths=skipped_paths)


def discover_excluded_roots(directory: Path) -> set[Path]:
    excluded = {
        directory / ".git",
        directory / "__pycache__",
        directory / ".smart-organize",
    }

    # Avoid reorganizing the application's own source tree when run from the project root.
    if (directory / "organizer").is_dir() and (directory / "main.py").exists():
        excluded.update(
            {
                directory / "organizer",
                directory / "tests",
                directory / "docs",
            }
        )

    return {path.resolve() for path in excluded if path.exists()}


def discover_excluded_files(directory: Path) -> set[Path]:
    if not ((directory / "organizer").is_dir() and (directory / "main.py").exists()):
        return set()

    candidates = {
        directory / "main.py",
        directory / "README.md",
        directory / "first_doc.md",
    }
    return {path.resolve() for path in candidates if path.exists()}


def should_ignore(path: Path, root: Path, ignore_patterns: tuple[str, ...]) -> bool:
    if not ignore_patterns:
        return False

    relative_path = path.relative_to(root).as_posix()
    for pattern in ignore_patterns:
        normalized = pattern.strip()
        if not normalized:
            continue
        if fnmatch(relative_path, normalized) or fnmatch(path.name, normalized):
            return True
        if normalized in relative_path.split("/"):
            return True
    return False
