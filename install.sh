#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BIN_DIR="${HOME}/.local/bin"
APP_DIR="${HOME}/.local/share/smart-organize/current"
STATE_DIR="${HOME}/.local/share/smart-organize"
TARGET="${BIN_DIR}/smart-organize"

mkdir -p "${BIN_DIR}"
mkdir -p "${APP_DIR}" "${STATE_DIR}"

rm -rf "${APP_DIR}/organizer"
cp "${SCRIPT_DIR}/main.py" "${APP_DIR}/main.py"
cp "${SCRIPT_DIR}/smart-organize" "${APP_DIR}/smart-organize"
cp "${SCRIPT_DIR}/README.md" "${APP_DIR}/README.md"
cp -R "${SCRIPT_DIR}/organizer" "${APP_DIR}/organizer"
chmod +x "${APP_DIR}/smart-organize" "${APP_DIR}/main.py"

cat > "${STATE_DIR}/install-state.json" <<EOF
{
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
printf 'Open a new terminal or run: export PATH="$HOME/.local/bin:$PATH"\n'
