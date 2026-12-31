#!/usr/bin/env bash
# LiderClip installer for Linux (per user, no root needed).
#
# Installs:
#   ~/.local/share/liderclip/app       application files
#   ~/.local/share/liderclip/venv      private Python environment with PySide6
#   ~/.local/bin/liderclip             launcher command
#   ~/.local/share/applications/liderclip.desktop
#   ~/.local/share/icons/hicolor/*/apps/liderclip.png
set -euo pipefail

APP_ID="liderclip"
SRC_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
PREFIX="${HOME}/.local"
SHARE_DIR="${PREFIX}/share/${APP_ID}"
APP_DIR="${SHARE_DIR}/app"
VENV_DIR="${SHARE_DIR}/venv"
BIN_DIR="${PREFIX}/bin"
DESKTOP_DIR="${PREFIX}/share/applications"
ICON_DIR="${PREFIX}/share/icons/hicolor"

say() { printf '  %s\n' "$1"; }

echo "LiderClip installer"
echo "-------------------"

# ---------------------------------------------------------------- Python check
if ! command -v python3 >/dev/null 2>&1; then
    echo "ERROR: python3 was not found. Install Python 3.12 or newer first." >&2
    exit 1
fi
PY_VERSION="$(python3 -c 'import sys; print("%d.%d" % sys.version_info[:2])')"
PY_OK="$(python3 -c 'import sys; print(1 if sys.version_info >= (3, 10) else 0)')"
if [ "$PY_OK" != "1" ]; then
    echo "ERROR: Python 3.10 or newer is required (found ${PY_VERSION}). LiderClip recommends Python 3.12+." >&2
    exit 1
fi
say "Python ${PY_VERSION} found"

# --------------------------------------------------------------- copy app files
mkdir -p "${APP_DIR}" "${BIN_DIR}" "${DESKTOP_DIR}"
for item in main.py requirements.txt README.md core database services settings ui tools assets; do
    if [ -e "${SRC_DIR}/${item}" ]; then
        rm -rf "${APP_DIR:?}/${item}"
        cp -a "${SRC_DIR}/${item}" "${APP_DIR}/${item}"
    fi
done
say "Application files copied to ${APP_DIR}"

# ------------------------------------------------------------------- PySide6
PYTHON_BIN="$(command -v python3)"
if python3 -c "import PySide6" >/dev/null 2>&1; then
    say "System PySide6 found"
    rm -rf "${VENV_DIR}"
else
    if [ ! -x "${VENV_DIR}/bin/python" ]; then
        if ! python3 -m venv "${VENV_DIR}" 2>/dev/null; then
            echo "ERROR: could not create a Python virtual environment." >&2
            echo "Debian/Ubuntu/Kali: sudo apt install python3-venv python3-pip" >&2
            echo "Fedora:            sudo dnf install python3-pip" >&2
            echo "Arch:              sudo pacman -S python-pip" >&2
            exit 1
        fi
    fi
    if ! "${VENV_DIR}/bin/python" -c "import PySide6" >/dev/null 2>&1; then
        say "Installing PySide6 into a private environment (needs internet once)..."
        "${VENV_DIR}/bin/python" -m pip install --quiet --upgrade pip >/dev/null 2>&1 || true
        if ! "${VENV_DIR}/bin/python" -m pip install --quiet -r "${APP_DIR}/requirements.txt"; then
            echo "ERROR: could not install PySide6. Check your internet connection and try again." >&2
            exit 1
        fi
    fi
    PYTHON_BIN="${VENV_DIR}/bin/python"
    say "Private Python environment ready"
fi

# -------------------------------------------------------------------- launcher
cat > "${BIN_DIR}/${APP_ID}" <<EOF
#!/usr/bin/env bash
exec "${PYTHON_BIN}" "${APP_DIR}/main.py" "\$@"
EOF
chmod +x "${BIN_DIR}/${APP_ID}"
say "Launcher created at ${BIN_DIR}/${APP_ID}"

# ----------------------------------------------------------------------- icons
for size in 16 24 32 48 64 128 256 512; do
    src="${APP_DIR}/assets/icons/${APP_ID}-${size}.png"
    if [ -f "${src}" ]; then
        install -Dm644 "${src}" "${ICON_DIR}/${size}x${size}/apps/${APP_ID}.png"
    fi
done
say "Icons installed"

# ---------------------------------------------------------------- desktop entry
cat > "${DESKTOP_DIR}/${APP_ID}.desktop" <<EOF
[Desktop Entry]
Type=Application
Version=1.0
Name=LiderClip
GenericName=Clipboard Manager
Comment=Your Clipboard. Your Privacy. Fast local clipboard manager for Linux
Exec=${BIN_DIR}/${APP_ID}
Icon=${APP_ID}
Terminal=false
Categories=Utility;
Keywords=clipboard;history;paste;manager;privacy;
StartupNotify=false
StartupWMClass=LiderClip
EOF
chmod 644 "${DESKTOP_DIR}/${APP_ID}.desktop"
command -v update-desktop-database >/dev/null 2>&1 && update-desktop-database "${DESKTOP_DIR}" >/dev/null 2>&1 || true
command -v gtk-update-icon-cache >/dev/null 2>&1 && gtk-update-icon-cache -qtf "${ICON_DIR}" >/dev/null 2>&1 || true
say "Desktop entry installed"

# ----------------------------------------------------- clipboard tool hint
if [ -n "${WAYLAND_DISPLAY:-}" ]; then
    if ! command -v wl-copy >/dev/null 2>&1; then
        echo "NOTE: wl-clipboard is not installed. On Wayland install it with your package manager:"
        echo "      sudo apt install wl-clipboard   (Debian/Ubuntu/Kali)"
        echo "      sudo dnf install wl-clipboard   (Fedora)"
        echo "      sudo pacman -S wl-clipboard     (Arch)"
    fi
else
    if ! command -v xclip >/dev/null 2>&1 && ! command -v xsel >/dev/null 2>&1; then
        echo "NOTE: xclip is not installed. On X11 install it with your package manager:"
        echo "      sudo apt install xclip   (Debian/Ubuntu/Kali)"
        echo "      sudo dnf install xclip   (Fedora)"
        echo "      sudo pacman -S xclip     (Arch)"
    fi
fi

echo
echo "LiderClip is installed."
echo "  Start it:   ${BIN_DIR}/${APP_ID}   (or find LiderClip in your application menu)"
echo "  Shortcut:   Ctrl + Shift + V opens the clipboard manager"
echo "  Settings:   enable 'Launch on system startup' inside LiderClip settings"
echo "  Uninstall:  ./uninstall.sh"
case ":${PATH}:" in
    *":${BIN_DIR}:"*) ;;
    *) echo "  NOTE: ${BIN_DIR} is not in your PATH. Add it to run the 'liderclip' command directly." ;;
esac
