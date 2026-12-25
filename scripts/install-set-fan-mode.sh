#!/usr/bin/env bash
# Install the root-only mbpfan curve helper to a fixed path the panel runs via pkexec.
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
DEST_DIR="/usr/local/libexec/too-hot-to-handle"
DEST_PY="${DEST_DIR}/set_fan_mode.py"
DIGEST_FILE="${ROOT}/set_fan_mode.py.sha256"

if [[ "$(id -u)" -ne 0 ]]; then
  echo "Run as root: sudo $0" >&2
  exit 1
fi

install -d -m 0755 "${DEST_DIR}"
install -m 0755 "${ROOT}/set_fan_mode.py" "${DEST_PY}"
install -m 0644 "${ROOT}/mbpfan_conf.py" "${DEST_DIR}/mbpfan_conf.py"
sha256sum "${DEST_PY}" | awk '{print $1}' > "${DIGEST_FILE}"
chmod 0644 "${DIGEST_FILE}"
echo "Installed ${DEST_PY}"
echo "Digest recorded in ${DIGEST_FILE}"