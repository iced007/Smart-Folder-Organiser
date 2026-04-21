#!/usr/bin/env bash

set -euo pipefail

REPO_URL="${SMART_ORGANIZE_REPO_URL:-https://github.com/iced007/Smart-Folder-Organiser}"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${HOME}/.local/share/smart-organize/current"
STATE_DIR="${HOME}/.local/share/smart-organize"
TARGET="${BIN_DIR}/smart-organize"
TEMP_DIR=""
BRANCH_USED=""

cleanup() {
  if [ -n "${TEMP_DIR}" ] && [ -d "${TEMP_DIR}" ]; then
    rm -rf "${TEMP_DIR}"
  fi
}

trap cleanup EXIT

download_repo_snapshot() {
  local branch archive_url archive_path
  TEMP_DIR="$(mktemp -d)"

  for branch in main master; do
    archive_url="${REPO_URL%/}/archive/refs/heads/${branch}.tar.gz"
    archive_path="${TEMP_DIR}/repo.tar.gz"
    if curl -fsSL "${archive_url}" -o "${archive_path}"; then
      tar -xzf "${archive_path}" -C "${TEMP_DIR}"
      BRANCH_USED="${branch}"
      find "${TEMP_DIR}" -mindepth 1 -maxdepth 1 -type d | head -n 1
      return 0
    fi
  done

  return 1
}

resolve_source_dir() {
  if [ -f "${SCRIPT_DIR}/main.py" ] && [ -d "${SCRIPT_DIR}/organizer" ] && [ -f "${SCRIPT_DIR}/smart-organize" ]; then
    printf '%s\n' "${SCRIPT_DIR}"
    return 0
  fi

  download_repo_snapshot
}

SOURCE_DIR="$(resolve_source_dir)"
if [ -z "${SOURCE_DIR}" ] || [ ! -d "${SOURCE_DIR}" ]; then
  printf 'Failed to download Smart Folder Organiser from %s\n' "${REPO_URL}" >&2
  exit 1
fi

mkdir -p "${BIN_DIR}" "${APP_DIR}" "${STATE_DIR}"

rm -rf "${APP_DIR}/organizer"
cp "${SOURCE_DIR}/main.py" "${APP_DIR}/main.py"
cp "${SOURCE_DIR}/smart-organize" "${APP_DIR}/smart-organize"
cp "${SOURCE_DIR}/README.md" "${APP_DIR}/README.md"
cp -R "${SOURCE_DIR}/organizer" "${APP_DIR}/organizer"
chmod +x "${APP_DIR}/smart-organize" "${APP_DIR}/main.py"

if [ -z "${BRANCH_USED}" ]; then
  BRANCH_USED="main"
fi

cat > "${STATE_DIR}/install-state.json" <<EOF
{
  "repo_url": "${REPO_URL}",
  "repo_branch": "${BRANCH_USED}",
  "source_root": "${SCRIPT_DIR}",
  "install_root": "${APP_DIR}",
  "installed_main_hash": "$(shasum -a 256 "${APP_DIR}/main.py" | awk '{print $1}')"
}
EOF

ln -sf "${APP_DIR}/smart-organize" "${TARGET}"

case ":${PATH}:" in
  *":${BIN_DIR}:"*)
    ;;
  *)
    SHELL_RC="${HOME}/.zshrc"
    if [ -n "${SHELL:-}" ] && [[ "${SHELL}" == *"bash" ]]; then
      SHELL_RC="${HOME}/.bashrc"
    fi

    if [ -f "${SHELL_RC}" ] && grep -Fq 'export PATH="$HOME/.local/bin:$PATH"' "${SHELL_RC}"; then
      :
    else
      printf '\nexport PATH="$HOME/.local/bin:$PATH"\n' >> "${SHELL_RC}"
    fi
    ;;
esac

printf 'Installed smart-organize to %s\n' "${TARGET}"
printf 'Repo: %s\n' "${REPO_URL}"
printf 'Branch: %s\n' "${BRANCH_USED}"
printf 'Open a new terminal or run: export PATH="$HOME/.local/bin:$PATH"\n'
