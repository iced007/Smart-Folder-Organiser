from __future__ import annotations

from dataclasses import dataclass, field
import hashlib
from pathlib import Path
import re
import shutil
import unicodedata


UNTITLED_PATTERN = re.compile(r"^untitled(?:[\s_-]*\(?\d+\)?)?$", re.IGNORECASE)


@dataclass(frozen=True)
class FileInfo:
    path: Path
    extension: str
    kind: str
    category: str
    text_preview: str = ""
    content_hash: str = ""
    related_key: str = ""


@dataclass(frozen=True)
class PlannedAction:
    source: Path
    destination: Path
    category: str
    reasons: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class CompletedAction:
    source: Path
    destination: Path
    category: str
    reasons: tuple[str, ...] = field(default_factory=tuple)


@dataclass(frozen=True)
class ScanResult:
    files: list[FileInfo]
    skipped_paths: list[Path]


@dataclass(frozen=True)
class DuplicateGroup:
    original: Path
    duplicates: tuple[Path, ...]


@dataclass(frozen=True)
class SummaryReport:
    renamed: int = 0
    grouped: int = 0
    skipped: int = 0
    duplicates_flagged: int = 0


def is_untitled(path: Path) -> bool:
    stem = path.stem.strip()
    return bool(UNTITLED_PATTERN.match(stem))


def slugify(value: str, fallback: str = "file") -> str:
    normalized = unicodedata.normalize("NFKD", value)
    ascii_text = normalized.encode("ascii", "ignore").decode("ascii")
    cleaned = re.sub(r"[^a-zA-Z0-9]+", "-", ascii_text).strip("-").lower()
    return cleaned or fallback


def unique_path(path: Path) -> Path:
    if not path.exists():
        return path

    candidate = path
    counter = 1
    while candidate.exists():
        candidate = path.with_name(f"{path.stem} ({counter}){path.suffix}")
        counter += 1
    return candidate


def safe_move(source: Path, destination: Path) -> Path:
    final_destination = unique_path(destination)
    final_destination.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(source), str(final_destination))
    return final_destination


def hash_file(path: Path, chunk_size: int = 65536) -> str:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as handle:
            while chunk := handle.read(chunk_size):
                digest.update(chunk)
    except OSError:
        return ""
    return digest.hexdigest()


def unique_directory_path(path: Path, used_paths: set[Path] | None = None) -> Path:
    used_paths = used_paths or set()
    if path not in used_paths and (not path.exists() or path.is_dir()):
        return path

    base_name = f"{path.name}-folder"
    candidate = path.with_name(base_name)
    counter = 1
    while candidate in used_paths or (candidate.exists() and not candidate.is_dir()):
        candidate = path.with_name(f"{base_name}-{counter}")
        counter += 1
    return candidate
