#!/usr/bin/env bash
# LiderClip uninstaller.
# Removes the application, launcher, desktop entry and icons.
# Clipboard history and settings are kept unless you pass --purge.
set -euo pipefail

APP_ID="liderclip"
PREFIX="${HOME}/.local"
SHARE_DIR="${PREFIX}/share/${APP_ID}"
APP_DIR="${SHARE_DIR}/app"
VENV_DIR="${SHARE_DIR}/venv"
BIN_DIR="${PREFIX}/bin"
DESKTOP_DIR="${PREFIX}/share/applications"
ICON_DIR="${PREFIX}/share/icons/hicolor"
CONFIG_DIR="${XDG_CONFIG_HOME:-${HOME}/.config}/${APP_ID}"
AUTOSTART_FILE="${XDG_CONFIG_HOME:-${HOME}/.config}/autostart/${APP_ID}.desktop"

PURGE=0
for arg in "$@"; do
    case "$arg" in
        --purge) PURGE=1 ;;
        -h|--help)
            echo "Usage: ./uninstall.sh [--purge]"
            echo "  --purge   also delete clipboard history, images, logs and settings"
            exit 0
            ;;
        *)
            echo "Unknown option: $arg" >&2
            exit 1
            ;;
    esac
done

echo "LiderClip uninstaller"
echo "---------------------"

# Stop a running instance (best effort)
if [ -x "${BIN_DIR}/${APP_ID}" ]; then
    "${BIN_DIR}/${APP_ID}" --quit >/dev/null 2>&1 || true
fi
sleep 0.3
if command -v pkill >/dev/null 2>&1; then
    pkill -f "${APP_DIR}/main.py" >/dev/null 2>&1 || true
fi

rm -f "${BIN_DIR}/${APP_ID}"
rm -f "${DESKTOP_DIR}/${APP_ID}.desktop"
rm -f "${AUTOSTART_FILE}"
for size in 16 24 32 48 64 128 256 512; do
    rm -f "${ICON_DIR}/${size}x${size}/apps/${APP_ID}.png"
done
rm -rf "${APP_DIR}" "${VENV_DIR}"

command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "${DESKTOP_DIR}" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -qtf "${ICON_DIR}" >/dev/null 2>&1 || true

echo "  Application, launcher, desktop entry and icons removed."

if [ "$PURGE" = "1" ]; then
    rm -rf "${SHARE_DIR}" "${CONFIG_DIR}"
    rm -rf "${XDG_CACHE_HOME:-${HOME}/.cache}/${APP_ID}"
    echo "  History, images, logs and settings deleted."
else
    echo "  Clipboard history and settings were kept:"
    echo "    ${SHARE_DIR}/history.db"
    echo "    ${CONFIG_DIR}/settings.json"
    echo "  Run './uninstall.sh --purge' to delete them too."
fi
echo "LiderClip is uninstalled."
