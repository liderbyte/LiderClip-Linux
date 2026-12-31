#!/usr/bin/env bash
# Build a portable AppImage (x86_64) for LiderClip.
#
# Output: dist/LiderClip-<version>-x86_64.AppImage
# Needs:  python3 + pip, internet (PySide6-Essentials wheel, appimagetool),
#         and FUSE (or run the tool with --appimage-extract-and-run below).
#
# The AppImage bundles PySide6-Essentials inside the AppDir and uses the
# system python3 (3.10+) as the interpreter. Clipboard access still uses the
# system tools: xclip/xsel on X11, wl-clipboard on Wayland.
set -euo pipefail

APP_ID="liderclip"
VERSION="1.0.0"
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT="${ROOT}/dist"
APPDIR="${OUT}/LiderClip.AppDir"
TOOLS="${OUT}/appimage-tools"
PY_PACKAGES="${APPDIR}/usr/lib/python-packages"
APP_FILES="${APPDIR}/usr/lib/liderclip"

command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 is required." >&2; exit 1; }
command -v curl >/dev/null 2>&1 || command -v wget >/dev/null 2>&1 || { echo "ERROR: curl or wget is required." >&2; exit 1; }

rm -rf "${APPDIR}" "${TOOLS}"
mkdir -p "${APP_FILES}" "${PY_PACKAGES}" \
         "${APPDIR}/usr/share/applications" \
         "${APPDIR}/usr/share/icons/hicolor/512x512/apps" \
         "${TOOLS}"

for item in main.py requirements.txt README.md core database services settings ui assets; do
    cp -a "${ROOT}/${item}" "${APP_FILES}/${item}"
done
find "${APP_FILES}" -name "__pycache__" -type d -prune -exec rm -rf {} +

cp "${SCRIPT_DIR}/${APP_ID}.desktop" "${APPDIR}/${APP_ID}.desktop"
cp "${SCRIPT_DIR}/${APP_ID}.desktop" "${APPDIR}/usr/share/applications/${APP_ID}.desktop"
cp "${ROOT}/assets/icons/${APP_ID}-512.png" "${APPDIR}/${APP_ID}.png"
cp "${ROOT}/assets/icons/${APP_ID}-512.png" "${APPDIR}/usr/share/icons/hicolor/512x512/apps/${APP_ID}.png"
if [ -f "${ROOT}/assets/icons/${APP_ID}-256.png" ]; then
    mkdir -p "${APPDIR}/usr/share/icons/hicolor/256x256/apps"
    cp "${ROOT}/assets/icons/${APP_ID}-256.png" "${APPDIR}/usr/share/icons/hicolor/256x256/apps/${APP_ID}.png"
fi

cat > "${APPDIR}/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
export PYTHONPATH="${HERE}/usr/lib/python-packages${PYTHONPATH:+:${PYTHONPATH}}"
export PYTHONDONTWRITEBYTECODE=1
exec python3 "${HERE}/usr/lib/liderclip/main.py" "$@"
EOF
chmod 755 "${APPDIR}/AppRun"

echo "Installing PySide6-Essentials into the AppDir (needs internet)..."
python3 -m pip install --quiet --no-compile --upgrade --target "${PY_PACKAGES}" "PySide6-Essentials>=6.6"
# Remove parts that are not needed at runtime to keep the AppImage smaller.
find "${PY_PACKAGES}" -name "__pycache__" -type d -prune -exec rm -rf {} + 2>/dev/null || true

TOOL="${TOOLS}/appimagetool-x86_64.AppImage"
if [ ! -x "${TOOL}" ]; then
    echo "Downloading appimagetool..."
    URL="https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-x86_64.AppImage"
    if command -v curl >/dev/null 2>&1; then
        curl -fsSL -o "${TOOL}" "${URL}"
    else
        wget -q -O "${TOOL}" "${URL}"
    fi
    chmod +x "${TOOL}"
fi

TARGET="${OUT}/LiderClip-${VERSION}-x86_64.AppImage"
if "${TOOL}" --version >/dev/null 2>&1; then
    ARCH=x86_64 "${TOOL}" "${APPDIR}" "${TARGET}"
else
    ARCH=x86_64 "${TOOL}" --appimage-extract-and-run "${APPDIR}" "${TARGET}"
fi
rm -rf "${APPDIR}"
echo "Built ${TARGET}"
