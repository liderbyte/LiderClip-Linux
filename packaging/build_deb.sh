#!/usr/bin/env bash
# Build a Debian package (.deb) for LiderClip (AMD64).
#
# Output: dist/liderclip_<version>_amd64.deb
# Needs:  dpkg-deb (from dpkg-dev / dpkg on Debian, Ubuntu, Kali, ...)
#
# The package uses the system Python 3 and the distribution PySide6 packages:
#   Ubuntu 24.04+ / Debian 13 / Kali:  sudo apt install python3-pyside6.qtwidgets
set -euo pipefail

APP_ID="liderclip"
VERSION="1.0.0"
ARCH="amd64"
SCRIPT_DIR="$(cd "$(dirname "$(readlink -f "$0")")" && pwd)"
ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"
OUT="${ROOT}/dist"
PKG="${OUT}/${APP_ID}_${VERSION}_${ARCH}"

if ! command -v dpkg-deb >/dev/null 2>&1; then
    echo "ERROR: dpkg-deb is required to build the .deb package." >&2
    exit 1
fi

rm -rf "${PKG}"
mkdir -p "${PKG}/DEBIAN" \
         "${PKG}/opt/${APP_ID}" \
         "${PKG}/usr/bin" \
         "${PKG}/usr/share/applications" \
         "${PKG}/usr/share/doc/${APP_ID}"

for item in main.py requirements.txt README.md core database services settings ui assets; do
    cp -a "${ROOT}/${item}" "${PKG}/opt/${APP_ID}/${item}"
done
find "${PKG}/opt/${APP_ID}" -name "__pycache__" -type d -prune -exec rm -rf {} +
find "${PKG}/opt/${APP_ID}" -name "*.pyc" -delete

cat > "${PKG}/usr/bin/${APP_ID}" <<'EOF'
#!/bin/sh
exec python3 /opt/liderclip/main.py "$@"
EOF
chmod 755 "${PKG}/usr/bin/${APP_ID}"

install -Dm644 "${SCRIPT_DIR}/${APP_ID}.desktop" "${PKG}/usr/share/applications/${APP_ID}.desktop"
for size in 16 24 32 48 64 128 256 512; do
    src="${ROOT}/assets/icons/${APP_ID}-${size}.png"
    if [ -f "${src}" ]; then
        install -Dm644 "${src}" "${PKG}/usr/share/icons/hicolor/${size}x${size}/apps/${APP_ID}.png"
    fi
done

cp "${ROOT}/README.md" "${PKG}/usr/share/doc/${APP_ID}/README.md"
if [ -f "${ROOT}/LICENSE" ]; then
    cp "${ROOT}/LICENSE" "${PKG}/usr/share/doc/${APP_ID}/copyright"
fi
cat > "${PKG}/usr/share/doc/${APP_ID}/changelog" <<EOF
${APP_ID} (${VERSION}) unstable; urgency=medium

  * Initial release: fast local-first clipboard manager for Linux.

 -- LiderClip <liderclip@localhost>  $(date -R)
EOF
gzip -9n "${PKG}/usr/share/doc/${APP_ID}/changelog"

INSTALLED_SIZE="$(du -sk "${PKG}/opt" "${PKG}/usr" | awk '{s+=$1} END {print s}')"

cat > "${PKG}/DEBIAN/control" <<EOF
Package: ${APP_ID}
Version: ${VERSION}
Section: utils
Priority: optional
Architecture: ${ARCH}
Maintainer: LiderClip <liderclip@localhost>
Installed-Size: ${INSTALLED_SIZE}
Depends: python3 (>= 3.10), python3-pyside6.qtwidgets | python3-pyside6.qtbase | python3-pyside6-all
Recommends: xclip | xsel, wl-clipboard, xdotool, libxcb-cursor0
Homepage: https://github.com/liderclip
Description: ultra-fast local-first clipboard manager for Linux
 LiderClip keeps a searchable history of your clipboard on your own computer.
 It classifies text, links, images, code snippets and file paths, supports
 pinning, categories and global shortcuts, and integrates with X11, Wayland
 and the system tray.
 .
 Privacy first: no cloud sync, no telemetry, no accounts and no network
 connections. All data stays in a local SQLite database.
EOF

(cd "${PKG}" && find . -type f ! -path "./DEBIAN/*" -exec md5sum {} + > DEBIAN/md5sums)

mkdir -p "${OUT}"
dpkg-deb --build --root-owner-group "${PKG}" "${OUT}/${APP_ID}_${VERSION}_${ARCH}.deb"
rm -rf "${PKG}"
echo "Built ${OUT}/${APP_ID}_${VERSION}_${ARCH}.deb"
