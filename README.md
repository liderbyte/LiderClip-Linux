<p align="center">
  <img src="assets/logo.png" alt="LiderClip" width="260">
</p>

<h3 align="center">Your Clipboard. Your Privacy.</h3>

<p align="center">
  An ultra-fast, local-first clipboard manager for Linux, built with Python and PySide6.<br>
  X11 and Wayland · system tray · global shortcuts · SQLite history · zero network access.
</p>

<p align="center">
  <img src="docs/screenshot-main.png" alt="LiderClip main window" width="360">
  &nbsp;&nbsp;
  <img src="docs/screenshot-settings.png" alt="LiderClip settings" width="360">
</p>

---

## Features

**Ultra fast**
- Starts quickly and stays light: PySide6 (Qt Widgets) with no heavy animation framework.
- Clipboard monitoring runs in a background worker thread. The GUI thread never waits on the clipboard.
- Event-driven wake-up on X11: the monitor polls on clipboard change notifications, not in a busy loop.
- SQLite in WAL mode with FTS5 full-text search. Searches are answered in milliseconds, even on large histories.
- History loads lazily, 40 items per page, as you scroll.
- Duplicate copies are merged into one entry instead of filling the history.

**Privacy first — 100% local**
- No cloud sync, no telemetry, no analytics, no tracking, no accounts, no external API calls.
- LiderClip makes **no network connections**. It works fully offline.
- History is stored in a local SQLite file: `~/.local/share/liderclip/history.db`.
- Excluded applications: clipboard content copied from selected apps (for example password managers) is not saved.
- Automatic cleanup: delete items older than N days, and optionally clear history on exit.
- Configurable maximum history size.

**Clipboard types**
Plain text · URLs and links · images · code snippets · colors (hex, color names, rgb/rgba, hsl/hsla, hsv) · phone numbers · email addresses · file paths. Each type has its own icon and can be filtered with the category selector.

**Cards**
Every card shows a preview, a type icon, the type label, an optional timestamp, a pin button, a paste button and a copy button. Click the copy button (or double-click the card) to put the content back on the system clipboard. Hover a text card to see the pin and paste buttons. Click **Paste** to put the exact item text on the clipboard, hide LiderClip, return focus to the previous application and send `Ctrl+V` there. If no usable paste backend exists, or the backend fails, LiderClip keeps the text on the clipboard and shows a clear manual-paste message instead of claiming success. The paste button is not shown for image cards. Rounded, minimal, dark design with a subtle blue accent (AMOLED Black is the default theme).

**Keyboard shortcuts**

| Action | Default | Notes |
| --- | --- | --- |
| Open clipboard manager | `Ctrl + Shift + V` | Global on X11 (works from any app) |
| Focus search | `Ctrl + K` | When the window is focused |
| Copy selected item | `Ctrl + C` | When the window is focused |
| Delete selected item | `Delete` | Removes the selected card |
| Close window | `Escape` | Hides to the system tray |

All five shortcuts can be changed in **Settings → Keyboard shortcuts**. Click a shortcut field, press the new key combination, and it is saved and applied immediately.

**Settings**
- Launch on system startup (XDG autostart entry)
- Start minimized in the system tray
- Maximum history items
- Automatic history cleanup (delete items older than N days)
- Clear history on exit
- Theme: AMOLED Black (default), Dark, Light
- Show / hide timestamps
- Keyboard shortcut configuration
- Paste status: detected session, active backend, availability, missing dependencies and setup help
- Privacy: save copied images, excluded applications list, clear all history
- About LiderClip

**Linux integration**
- X11 (native global hotkeys through libX11, no extra daemon) and Wayland (through `wl-clipboard`).
- System tray icon with Open, Settings, Clear history and Quit.
- `.desktop` entry and HiDPI icon theme entries.
- Handles missing clipboard tools gracefully: it shows a notice and keeps working with the Qt clipboard fallback.
- Single instance: launching LiderClip again toggles the existing window (`liderclip --toggle`).
- Automatic recovery from a corrupted database (the broken file is kept as `history.db.corrupt-*` and a fresh one is created).

---

## Requirements

- Linux AMD64 (x86_64). Tested with Ubuntu, Debian, Kali, Fedora and Arch where dependencies are available.
- Python 3.12+ recommended (3.10+ works).
- PySide6 (Qt 6 Widgets).
- A clipboard tool for your session:
  - X11: `xclip` (preferred) or `xsel`
  - Wayland: `wl-clipboard` (`wl-copy` / `wl-paste`)
- Optional: `xdotool` (X11): reads the active window for excluded applications and sends `Ctrl+V` for the Paste button.
- Optional input tools for automatic Paste on Wayland (install only what your desktop allows):
  - `wtype`: Sway, Hyprland and other wlroots-based compositors (GNOME and KDE block it).
  - `dotool`: alternative for the same compositors.
  - `kdotool`: KDE Plasma (uses KWin scripting).
  - `ydotool`: any Wayland desktop, but only when `ydotoold` is running and your user can write to its socket (`/run/ydotoold.sock` or `/tmp/.ydotool_socket`). This needs uinput access, which you must configure yourself.

LiderClip never asks for root and never changes system permissions or udev rules.

Install clipboard tools with your package manager:

```bash
# Debian / Ubuntu / Kali
sudo apt install python3 python3-venv python3-pip xclip wl-clipboard xdotool

# Fedora
sudo dnf install python3 python3-pip xclip wl-clipboard xdotool

# Arch
sudo pacman -S python python-pip xclip wl-clipboard xdotool
```

---

## Install

### Option 1: installer script (per user, no root)

```bash
./install.sh
```

This copies the app to `~/.local/share/liderclip/app`, creates a private Python environment with PySide6 when your system Python has no PySide6, adds the `liderclip` command to `~/.local/bin`, installs the `.desktop` entry and icons. Then start **LiderClip** from your application menu or run:

```bash
liderclip
```

### Option 2: run from source

```bash
python3 -m pip install -r requirements.txt   # or use a virtual environment
./run.sh
```

### Option 3: Debian package (.deb)

A ready package is built at `dist/liderclip_1.0.0_amd64.deb`:

```bash
sudo apt install ./dist/liderclip_1.0.0_amd64.deb
liderclip
```

On Ubuntu 24.04+, Debian 13 and Kali the package dependency `python3-pyside6.qtwidgets` is available from the distribution repositories. To rebuild the package:

```bash
./packaging/build_deb.sh
```

### Option 4: AppImage (portable, x86_64)

```bash
./packaging/build_appimage.sh
chmod +x dist/LiderClip-1.0.0-x86_64.AppImage
./dist/LiderClip-1.0.0-x86_64.AppImage
```

The AppImage build script bundles PySide6-Essentials inside the AppDir and downloads `appimagetool`. It needs internet access once while building. Clipboard access still uses the system `xclip` / `wl-clipboard` tools.

---

## Usage

1. Start LiderClip. It runs in the system tray.
2. Copy something in any application.
3. Press `Ctrl + Shift + V` to open the clipboard manager.
4. Type to search, pick a category, click a card to select it, click the copy button to copy it back, or hover a text card and click the paste button to paste it into the previous application.
5. Press `Escape` or `Ctrl + Shift + V` again to hide the window.

Command line options:

```
liderclip                 start (or toggle the running instance)
liderclip --minimized     start hidden in the tray
liderclip --toggle        show/hide the running instance (used for Wayland shortcuts)
liderclip --clear-history delete the stored history and exit
liderclip --quit          stop the running instance
liderclip --version       print the version
```

### Wayland

- Clipboard access uses `wl-copy` / `wl-paste` from `wl-clipboard`. Install it first.
- Wayland does not allow normal applications to grab global keys directly. Add a custom shortcut in your desktop's keyboard settings with the command:

  ```bash
  liderclip --toggle
  ```

  The Settings window shows this hint on Wayland. On KDE Plasma, GNOME, XFCE and most compositors this creates a working global shortcut for opening LiderClip.
- `xclip` and `xdotool` only see XWayland windows, so excluded applications are most reliable on X11.
- **Paste on Wayland:** LiderClip detects the session and desktop, then picks the best tool the compositor allows. GNOME and KDE Plasma block `wtype` and `dotool`, so LiderClip does not try them there. On KDE it can use `kdotool`. On any Wayland desktop it can use `ydotool` when the daemon socket is ready. On Sway, Hyprland and other wlroots-based compositors it prefers `wtype`, then `dotool`, then `ydotool`. Wayland does not let normal apps query the focused window, so LiderClip relies on the compositor to return focus when it hides. When no usable tool exists, or injection fails, the Paste button keeps the text on the clipboard and shows "Copied — press Ctrl+V to paste manually" with the reason. **Settings → Paste** shows the detected session, active backend, missing dependencies and setup help. See `docs/PASTE_TESTING.md` for a manual test guide.

---

## Privacy

LiderClip stores everything locally:

| Data | Location |
| --- | --- |
| Clipboard history (SQLite) | `~/.local/share/liderclip/history.db` |
| Copied images | `~/.local/share/liderclip/images/*.png` |
| Log file | `~/.local/share/liderclip/logs/liderclip.log` |
| Settings | `~/.config/liderclip/settings.json` |
| Autostart entry (optional) | `~/.config/autostart/liderclip.desktop` |

- The source code contains no remote connections: no HTTP clients, no telemetry, no update checks. The only socket it opens is a local abstract Unix socket used to talk to its own running instance.
- Use **Settings → Privacy & data → Excluded applications** to skip apps like `keepassxc` or `bitwarden` (one window class per line).
- Use **Clear all history** to delete everything immediately.
- Use **Clear history on exit** to keep nothing between sessions.

---

## Architecture

```
main.py                  Application entry point (CLI, tray, single instance, wiring)
core/
  clipboard.py           Clipboard backends (X11/xclip, Wayland/wl-clipboard, Qt fallback) + async monitor
  detector.py            Content classification (text, link, code, color, number, mail, file path)
  models.py              Shared data model
database/
  database.py            SQLite storage, FTS5 search, dedupe, trimming, corruption recovery
services/
  autostart.py           XDG autostart entry
  desktop.py             Session detection, active window class, excluded app matching
  hotkeys.py             Global shortcuts (X11 XGrabKey through ctypes / libX11)
  paste.py               Session detection and paste backends (xdotool / wtype / dotool / ydotool / kdotool)
  single_instance.py     Single instance communication (Linux abstract socket)
ui/
  window.py              Main window (header, search, cards list, floating bottom controls)
  settings_dialog.py     Settings window
  widgets.py             Clipboard card, toggle switch, icon button, elided label
  icons.py               Lucide-style vector icons drawn with QPainter
  theme.py               AMOLED Black (default) / Dark / Light themes and stylesheet
settings/
  settings.py            JSON settings, defaults and validation
assets/
  logo.png               Approved brand logo
  logo-icon.png          Clipboard emblem (transparent background)
  icons/liderclip-*.png  Application icons (16 to 512 px)
tests/
  test_database.py       Storage, dedupe, search, trimming, corruption recovery
  test_detector.py       Content detection
  test_settings.py       Settings and shortcut parsing
  test_clipboard.py      Monitor worker, dedupe, suppression, images
  test_window.py         Headless UI behaviour (cards, copy, delete, filters, dialog, paste)
  test_paste.py          Mocked paste session detection, backend selection and injection
tools/
  make_assets.py         Regenerates images and icons from logo.png
packaging/
  build_deb.sh           Debian package builder
  build_appimage.sh      AppImage builder
  liderclip.desktop      Desktop entry
```

Thread model: clipboard monitoring runs in a daemon worker thread and delivers captures to the GUI through Qt queued signals. The X11 hotkey listener runs in its own thread and reports key presses through a queued signal as well. SQLite access is protected by a re-entrant lock.

---

## Tests

Automated tests use the standard library `unittest` (no extra dependencies). The UI tests run headless with the Qt offscreen platform.

```bash
python3 -m unittest discover -s tests -v
```

---

## Build and assets

```bash
python3 tools/make_assets.py       # regenerate logo-icon.png and icon sizes from logo.png
./packaging/build_deb.sh           # dist/liderclip_1.0.0_amd64.deb
./packaging/build_appimage.sh      # dist/LiderClip-1.0.0-x86_64.AppImage
```

---

## Troubleshooting

- **"Could not copy. Install xclip (X11) or wl-clipboard (Wayland)."** Install the clipboard tool for your session (see Requirements).
- **Paste button copies but does not paste automatically.** Open **Settings → Paste** to see the detected session, active backend and missing tools. On GNOME and KDE Wayland, `wtype` and `dotool` do not work by design. On Sway, Hyprland and other wlroots compositors install `wtype`. On KDE install `kdotool`. For `ydotool`, make sure `ydotoold` is running and `YDOTOOL_SOCKET` points to a writable socket. See `docs/PASTE_TESTING.md`.
- **Global shortcut does not open LiderClip.** Another application may already use `Ctrl + Shift + V`. Change the shortcut in Settings → Keyboard shortcuts.
- **Window does not appear.** LiderClip may be hidden in the tray or started minimized. Run `liderclip --toggle` or click the tray icon.
- **History disappeared.** Check the log at `~/.local/share/liderclip/logs/liderclip.log`. If the database was corrupted, the old file is kept as `history.db.corrupt-*` next to the new one.
- **Qt platform error about `libxcb-cursor`.** Install `libxcb-cursor0` (Debian/Ubuntu/Kali).

---

## Uninstall

```bash
./uninstall.sh            # remove the app, launcher, desktop entry and icons
./uninstall.sh --purge    # also delete history, images, logs and settings
```

For the Debian package: `sudo apt remove liderclip` (add `--purge` to remove settings too).

---

## License

MIT License. See [LICENSE](LICENSE).
