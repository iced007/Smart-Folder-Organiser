from __future__ import annotations

from collections import defaultdict
from pathlib import Path
import mimetypes
import re

from organizer.utils import DuplicateGroup, FileInfo, PlannedAction, SummaryReport, is_untitled, slugify, unique_directory_path


DEFAULT_CATEGORIES: dict[str, list[str]] = {
    "Images": [".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg"],
    "Documents": [".pdf", ".docx", ".doc", ".txt", ".md", ".rtf"],
    "Code": [".py", ".js", ".ts", ".jsx", ".tsx", ".java", ".c", ".cpp", ".json", ".html", ".css"],
    "Videos": [".mp4", ".mov", ".avi", ".mkv", ".webm"],
}

CONTENT_CATEGORY_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("Notes", ("meeting notes", "todo", "checklist", "journal", "brainstorm", "minutes", "action items")),
    ("Data", ("id,name", "select ", "insert into", "update ", "dataset", "rows", "columns", "csv", "tsv")),
    ("Web", ("<!doctype html", "<html", "<body", "<head", "{", "function ", "const ", "import ", "export ")),
    ("Configs", ("api_key", "secret", "token", "database_url", "host:", "port:", "version:", "services:")),
)

COMMON_RELATED_STOPWORDS = {
    "and",
    "the",
    "for",
    "with",
    "from",
    "final",
    "draft",
    "copy",
    "edited",
    "image",
    "images",
    "video",
    "videos",
    "photo",
    "photos",
    "screenshot",
    "document",
    "documents",
    "note",
    "notes",
    "file",
    "files",
    "img",
    "mov",
    "clip",
}

RELATED_CATEGORY_BONUS: dict[tuple[str, str], float] = {
    ("Documents", "Images"): 0.35,
    ("Documents", "Videos"): 0.35,
    ("Images", "Videos"): 0.30,
    ("Code", "Web"): 0.45,
    ("Documents", "Notes"): 0.40,
    ("Documents", "Data"): 0.25,
}

SIGNATURE_KINDS = {
    b"%PDF": "pdf",
    b"\x89PNG\r\n\x1a\n": "image",
    b"\xff\xd8\xff": "image",
    b"GIF87a": "image",
    b"GIF89a": "image",
    b"PK\x03\x04": "archive",
}

TEXT_EXTENSIONS = {
    ".txt",
    ".md",
    ".py",
    ".js",
    ".ts",
    ".json",
    ".html",
    ".css",
    ".csv",
    ".log",
    ".yaml",
    ".yml",
}


def categorize_file(path: Path, categories: dict[str, list[str]]) -> str:
    extension = path.suffix.lower()
    for category, extensions in categories.items():
        if extension in extensions:
            return category

    inferred_from_content = categorize_from_content(path)
    if inferred_from_content is not None:
        return inferred_from_content

    mime_type, _ = mimetypes.guess_type(path.name)
    if mime_type:
        major_type = mime_type.split("/", 1)[0]
        if major_type == "image":
            return "Images"
        if major_type == "video":
            return "Videos"
        if major_type == "text":
            return "Documents"

    return "Other"


def categorize_from_content(path: Path) -> str | None:
    kind = detect_kind(path)
    if kind not in {"text", "code", "document"}:
        return None

    preview = extract_text_preview(path, kind, max_lines=8).lower()
    if not preview:
        return None

    extension = path.suffix.lower()
    if extension in {".json", ".yaml", ".yml", ".toml", ".ini", ".env"}:
        return "Configs"
    if extension in {".csv", ".tsv", ".sql"}:
        return "Data"
    if extension in {".html", ".css"}:
        return "Web"

    for category, markers in CONTENT_CATEGORY_RULES:
        if any(marker in preview for marker in markers):
            return category

    return None


def detect_kind(path: Path) -> str:
    sample = read_sample(path)

    for signature, kind in SIGNATURE_KINDS.items():
        if sample.startswith(signature):
            return kind

    if len(sample) >= 12 and sample[4:8] == b"ftyp":
        return "video"

    extension = path.suffix.lower()
    if extension in TEXT_EXTENSIONS:
        return "text"
    if extension in {".py", ".js", ".ts", ".java", ".c", ".cpp"}:
        return "code"
    if extension in {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg"}:
        return "image"
    if extension in {".mp4", ".mov", ".avi", ".mkv", ".webm"}:
        return "video"
    if extension in {".pdf", ".doc", ".docx", ".rtf"}:
        return "document"

    if looks_like_text(sample):
        return "text"
    return "binary"


def looks_like_text(sample: bytes) -> bool:
    if not sample:
        return True

    text_characters = bytearray({7, 8, 9, 10, 12, 13, 27} | set(range(0x20, 0x100)))
    non_text = sample.translate(None, text_characters)
    return len(non_text) / len(sample) < 0.10


def extract_text_preview(path: Path, kind: str, max_lines: int = 3) -> str:
    if kind not in {"text", "code", "document"}:
        return ""

    try:
        with path.open("r", encoding="utf-8", errors="ignore") as handle:
            content = handle.read(4096)
    except OSError:
        return ""

    lines = []
    for raw_line in content.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        lines.append(line)
        if len(lines) >= max_lines:
            break
    return "\n".join(lines)


def plan_actions(
    files: list[FileInfo],
    root: Path,
    create_category_folders: bool,
    duplicate_mode: str = "keep",
) -> tuple[list[PlannedAction], list[DuplicateGroup], SummaryReport]:
    actions: list[PlannedAction] = []
    duplicate_groups = detect_duplicate_groups(files)
    related_groups = build_related_groups(files)
    directory_cache: dict[tuple[Path, str], Path] = {}
    reserved_directories: set[Path] = set()
    duplicate_lookup = {
        duplicate: group.original
        for group in duplicate_groups
        for duplicate in group.duplicates
    }

    for file_info in files:
        destination = file_info.path
        reasons: list[str] = []

        if is_untitled(file_info.path):
            better_name = suggest_name(file_info)
            destination = destination.with_name(f"{better_name}{file_info.path.suffix.lower()}")
            reasons.append("rename untitled file")

        if file_info.path in duplicate_lookup and duplicate_mode == "group":
            duplicates_dir = resolve_planned_directory(root, "Duplicates", directory_cache, reserved_directories)
            category_dir = resolve_planned_directory(duplicates_dir, file_info.category, directory_cache, reserved_directories)
            destination = category_dir / destination.name
            reasons.append(f"flag duplicate of {duplicate_lookup[file_info.path].name}")
        elif create_category_folders:
            related_group = related_groups.get(file_info.path)
            if related_group is not None:
                related_dir = resolve_planned_directory(root, related_group, directory_cache, reserved_directories)
                category_dir = resolve_planned_directory(related_dir, file_info.category, directory_cache, reserved_directories)
                destination = category_dir / destination.name
                reasons.append(f"group related files under {related_group}")
            else:
                category_dir = resolve_planned_directory(root, file_info.category, directory_cache, reserved_directories)
                destination = category_dir / destination.name
            reasons.append(f"move into {file_info.category} folder")

        if destination != file_info.path:
            actions.append(
                PlannedAction(
                    source=file_info.path,
                    destination=destination,
                    category=file_info.category,
                    reasons=tuple(reasons),
                )
            )

    summary = build_summary(actions, duplicate_groups)
    return actions, duplicate_groups, summary


def suggest_name(file_info: FileInfo) -> str:
    preview = file_info.text_preview
    if preview:
        first_phrase = preview.splitlines()[0].split(".")[0]
        first_phrase = re.sub(r"^[#>\-\*\d\.\)\s]+", "", first_phrase).strip()
        if first_phrase:
            return slugify(first_phrase, fallback=f"{file_info.kind}-file")

    extension = file_info.extension.lower()
    if file_info.kind == "code":
        return slugify(extension.removeprefix(".") + "-script", fallback="code-file")
    if file_info.kind == "text":
        return "text-note"
    if file_info.kind == "pdf":
        return "pdf-document"
    if file_info.kind == "document":
        return "document-file"
    if file_info.kind == "image":
        return "image-file"
    if file_info.kind == "video":
        return "video-file"
    return slugify(file_info.category.lower() + "-file", fallback="file")


def read_sample(path: Path, size: int = 512) -> bytes:
    try:
        with path.open("rb") as handle:
            return handle.read(size)
    except OSError:
        return b""


def detect_duplicate_groups(files: list[FileInfo]) -> list[DuplicateGroup]:
    grouped: dict[str, list[Path]] = defaultdict(list)
    for file_info in files:
        if file_info.content_hash:
            grouped[file_info.content_hash].append(file_info.path)

    duplicate_groups: list[DuplicateGroup] = []
    for paths in grouped.values():
        if len(paths) < 2:
            continue
        sorted_paths = tuple(sorted(paths))
        duplicate_groups.append(
            DuplicateGroup(
                original=sorted_paths[0],
                duplicates=sorted_paths[1:],
            )
        )
    return sorted(duplicate_groups, key=lambda group: str(group.original))


def build_summary(actions: list[PlannedAction], duplicate_groups: list[DuplicateGroup]) -> SummaryReport:
    renamed = 0
    grouped = 0

    for action in actions:
        if any("rename untitled file" == reason for reason in action.reasons):
            renamed += 1
        if any(
            reason.startswith("move into ")
            or reason.startswith("flag duplicate")
            or reason.startswith("group related files under ")
            for reason in action.reasons
        ):
            grouped += 1

    duplicates_flagged = sum(len(group.duplicates) for group in duplicate_groups)
    return SummaryReport(
        renamed=renamed,
        grouped=grouped,
        duplicates_flagged=duplicates_flagged,
    )


def derive_related_key(path: Path, text_preview: str) -> str:
    raw_tokens = re.split(r"[^a-zA-Z0-9]+", f"{path.stem} {text_preview.splitlines()[0] if text_preview else ''}".lower())
    filtered_tokens = [
        token
        for token in raw_tokens
        if len(token) >= 3 and not token.isdigit() and token not in COMMON_RELATED_STOPWORDS
    ]
    if not filtered_tokens:
        return ""

    prioritized = filtered_tokens[:2]
    return slugify("-".join(prioritized), fallback="")


def build_related_groups(files: list[FileInfo]) -> dict[Path, str]:
    clusters = infer_related_clusters(files)
    path_to_group: dict[Path, str] = {}
    for cluster in clusters:
        if len(cluster) < 2:
            continue
        group_name = name_related_cluster(cluster)
        for member in cluster:
            path_to_group[member.path] = group_name
    return path_to_group


def infer_related_clusters(files: list[FileInfo]) -> list[list[FileInfo]]:
    if not files:
        return []

    indexed_files = list(files)
    parents = list(range(len(indexed_files)))

    def find(index: int) -> int:
        while parents[index] != index:
            parents[index] = parents[parents[index]]
            index = parents[index]
        return index

    def union(left: int, right: int) -> None:
        left_root = find(left)
        right_root = find(right)
        if left_root != right_root:
            parents[right_root] = left_root

    for left_index in range(len(indexed_files)):
        for right_index in range(left_index + 1, len(indexed_files)):
            score = relatedness_score(indexed_files[left_index], indexed_files[right_index])
            if score >= 0.95:
                union(left_index, right_index)

    grouped_indexes: dict[int, list[FileInfo]] = defaultdict(list)
    for index, file_info in enumerate(indexed_files):
        grouped_indexes[find(index)].append(file_info)

    return list(grouped_indexes.values())


def relatedness_score(left: FileInfo, right: FileInfo) -> float:
    score = 0.0

    left_tokens = extract_related_tokens(left)
    right_tokens = extract_related_tokens(right)
    shared_tokens = left_tokens & right_tokens
    if shared_tokens:
        score += min(len(shared_tokens) * 0.55, 1.1)

    if left.related_key and left.related_key == right.related_key:
        score += 0.65

    if left.path.stem[:8].lower() == right.path.stem[:8].lower():
        score += 0.35

    category_pair = tuple(sorted((left.category, right.category)))
    score += RELATED_CATEGORY_BONUS.get(category_pair, 0.0)

    left_parent = left.path.parent.name.lower()
    right_parent = right.path.parent.name.lower()
    if left_parent and left_parent == right_parent and left_parent not in {"", "."}:
        score += 0.25

    return score


def extract_related_tokens(file_info: FileInfo) -> set[str]:
    preview_line = file_info.text_preview.splitlines()[0] if file_info.text_preview else ""
    raw_tokens = re.split(r"[^a-zA-Z0-9]+", f"{file_info.path.stem} {preview_line}".lower())
    return {
        token
        for token in raw_tokens
        if len(token) >= 3 and not token.isdigit() and token not in COMMON_RELATED_STOPWORDS
    }


def name_related_cluster(cluster: list[FileInfo]) -> str:
    shared_tokens: set[str] | None = None
    for file_info in cluster:
        tokens = extract_related_tokens(file_info)
        shared_tokens = tokens if shared_tokens is None else shared_tokens & tokens

    if shared_tokens:
        ordered_shared_tokens = ordered_cluster_tokens(cluster, shared_tokens)
        return slugify("-".join(ordered_shared_tokens[:2]), fallback="related-files")

    related_key_counts: dict[str, int] = defaultdict(int)
    for file_info in cluster:
        if file_info.related_key:
            related_key_counts[file_info.related_key] += 1

    if related_key_counts:
        ranked_related_keys = sorted(related_key_counts.items(), key=lambda item: (-item[1], item[0]))
        return ranked_related_keys[0][0]

    token_counts: dict[str, int] = defaultdict(int)
    for file_info in cluster:
        for token in extract_related_tokens(file_info):
            token_counts[token] += 1

    ranked_tokens = sorted(token_counts.items(), key=lambda item: (-item[1], item[0]))
    chosen_tokens = [token for token, _ in ranked_tokens[:2]]
    if chosen_tokens:
        return slugify("-".join(chosen_tokens), fallback="related-files")

    fallback = cluster[0].related_key or cluster[0].category.lower()
    return slugify(fallback, fallback="related-files")


def ordered_cluster_tokens(cluster: list[FileInfo], allowed_tokens: set[str]) -> list[str]:
    ordered: list[str] = []
    seen: set[str] = set()
    for file_info in cluster:
        preview_line = file_info.text_preview.splitlines()[0] if file_info.text_preview else ""
        raw_tokens = re.split(r"[^a-zA-Z0-9]+", f"{file_info.path.stem} {preview_line}".lower())
        for token in raw_tokens:
            if token in allowed_tokens and token not in seen:
                ordered.append(token)
                seen.add(token)
    return ordered or sorted(allowed_tokens)


def resolve_planned_directory(
    parent: Path,
    preferred_name: str,
    directory_cache: dict[tuple[Path, str], Path],
    reserved_directories: set[Path],
) -> Path:
    key = (parent, preferred_name)
    if key in directory_cache:
        return directory_cache[key]

    candidate = unique_directory_path(parent / preferred_name, used_paths=reserved_directories)
    directory_cache[key] = candidate
    reserved_directories.add(candidate)
    return candidate
