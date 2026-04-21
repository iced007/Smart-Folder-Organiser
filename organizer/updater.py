from __future__ import annotations

import hashlib
import io
import json
from pathlib import Path
import shutil
import tarfile
import tempfile
from urllib.error import URLError
from urllib.request import urlopen

from organizer.utils import hash_file


APP_HOME = Path.home() / ".local" / "share" / "smart-organize"
STATE_FILE = APP_HOME / "install-state.json"
DEFAULT_BRANCH_CANDIDATES = ("main", "master")
REMOTE_TIMEOUT_SECONDS = 10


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


def source_update_available(current_root: Path) -> tuple[bool, str | None]:
    state = load_install_state()

    source_root_value = state.get("source_root")
    if source_root_value:
        source_root = Path(source_root_value).expanduser().resolve()
        current_root = current_root.resolve()
        source_main = source_root / "main.py"
        current_main = current_root / "main.py"

        if source_main.exists() and current_main.exists() and source_root != current_root:
            return hash_file(source_main) != hash_file(current_main), str(source_root)

    repo_url = state.get("repo_url")
    if repo_url:
        repo_branch = state.get("repo_branch")
        current_main = current_root.resolve() / "main.py"
        remote_hash, branch_used = fetch_remote_main_hash(repo_url, preferred_branch=repo_branch)
        if remote_hash and current_main.exists():
            return remote_hash != hash_file(current_main), f"{repo_url} ({branch_used})"

    return False, None


def sync_installed_app(install_root: Path | None = None) -> bool:
    state = load_install_state()
    install_root = install_root.resolve() if install_root is not None else runtime_root()

    source_root_value = state.get("source_root")
    if source_root_value:
        source_root = Path(source_root_value).expanduser().resolve()
        if source_root.exists():
            sync_app_from_directory(source_root, install_root, state)
            return True

    repo_url = state.get("repo_url")
    if repo_url:
        repo_branch = state.get("repo_branch")
        resolved_branch = sync_app_from_repo(repo_url, install_root, preferred_branch=repo_branch, state=state)
        return resolved_branch is not None

    return False


def sync_app_from_directory(source_root: Path, install_root: Path | None = None, state: dict | None = None) -> None:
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

    state = state or load_install_state()
    state.update(
        {
            "source_root": str(source_root),
            "install_root": str(install_root),
            "installed_main_hash": hash_file(install_root / "main.py"),
        }
    )
    save_install_state(state)


def sync_app_from_repo(
    repo_url: str,
    install_root: Path | None = None,
    preferred_branch: str | None = None,
    state: dict | None = None,
) -> str | None:
    install_root = install_root.resolve() if install_root is not None else runtime_root()
    download_result = download_repo_snapshot(repo_url, preferred_branch=preferred_branch)
    if download_result is None:
        return None

    extracted_root, branch_used = download_result
    sync_app_from_directory(extracted_root, install_root, state=state)

    state = state or load_install_state()
    state.update(
        {
            "repo_url": repo_url,
            "repo_branch": branch_used,
            "install_root": str(install_root),
            "installed_main_hash": hash_file(install_root / "main.py"),
        }
    )
    save_install_state(state)
    return branch_used


def fetch_remote_main_hash(repo_url: str, preferred_branch: str | None = None) -> tuple[str | None, str | None]:
    for branch in branch_candidates(preferred_branch):
        raw_url = github_raw_main_url(repo_url, branch)
        if raw_url is None:
            continue
        try:
            with urlopen(raw_url, timeout=REMOTE_TIMEOUT_SECONDS) as response:
                contents = response.read()
        except URLError:
            continue
        return hashlib.sha256(contents).hexdigest(), branch
    return None, None


def download_repo_snapshot(repo_url: str, preferred_branch: str | None = None) -> tuple[Path, str] | None:
    archive_candidates = github_archive_urls(repo_url, preferred_branch)
    for branch, archive_url in archive_candidates:
        try:
            with urlopen(archive_url, timeout=REMOTE_TIMEOUT_SECONDS) as response:
                archive_data = response.read()
        except URLError:
            continue

        temp_dir = Path(tempfile.mkdtemp(prefix="smart-organize-update-"))
        try:
            with tarfile.open(fileobj=io.BytesIO(archive_data), mode="r:gz") as archive:
                archive.extractall(temp_dir)
        except tarfile.TarError:
            shutil.rmtree(temp_dir, ignore_errors=True)
            continue

        children = [path for path in temp_dir.iterdir() if path.is_dir()]
        if not children:
            shutil.rmtree(temp_dir, ignore_errors=True)
            continue
        return children[0], branch
    return None


def branch_candidates(preferred_branch: str | None = None) -> tuple[str, ...]:
    ordered = []
    if preferred_branch:
        ordered.append(preferred_branch)
    for branch in DEFAULT_BRANCH_CANDIDATES:
        if branch not in ordered:
            ordered.append(branch)
    return tuple(ordered)


def github_archive_urls(repo_url: str, preferred_branch: str | None = None) -> list[tuple[str, str]]:
    normalized_repo = normalize_repo_url(repo_url)
    if normalized_repo is None:
        return []
    return [
        (branch, f"{normalized_repo}/archive/refs/heads/{branch}.tar.gz")
        for branch in branch_candidates(preferred_branch)
    ]


def github_raw_main_url(repo_url: str, branch: str) -> str | None:
    slug = github_repo_slug(repo_url)
    if slug is None:
        return None
    return f"https://raw.githubusercontent.com/{slug}/{branch}/main.py"


def normalize_repo_url(repo_url: str) -> str | None:
    repo_url = repo_url.strip().rstrip("/")
    if repo_url.startswith("https://github.com/"):
        return repo_url
    if repo_url.count("/") == 1 and "github.com" not in repo_url:
        return f"https://github.com/{repo_url}"
    return None


def github_repo_slug(repo_url: str) -> str | None:
    normalized = normalize_repo_url(repo_url)
    if normalized is None:
        return None
    return normalized.removeprefix("https://github.com/")
