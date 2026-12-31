#!/usr/bin/env python3
"""LiderClip — ultra-fast Linux clipboard manager.

Entry point: wires together settings, the local SQLite history, the clipboard
monitor, the main window, the tray icon and global shortcuts.
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from settings.settings import APP_ID, APP_NAME, APP_VERSION, TAGLINE, Settings, data_dir  # noqa: E402

logger = logging.getLogger("liderclip")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="liderclip",
        description=f"{APP_NAME} — {TAGLINE} (fast, local-only Linux clipboard manager)",
    )
    parser.add_argument("--version", action="version", version=f"{APP_NAME} {APP_VERSION}")
    parser.add_argument("--minimized", action="store_true", help="start hidden in the system tray")
    parser.add_argument(
        "--toggle",
        action="store_true",
        help="show or hide the running instance (for Wayland keyboard shortcuts)",
    )
    parser.add_argument(
        "--clear-history", action="store_true", help="delete the saved clipboard history and exit"
    )
    parser.add_argument("--quit", action="store_true", help="stop the running LiderClip instance")
    parser.add_argument("--no-tray", action="store_true", help="do not create a system tray icon")
    return parser.parse_args(argv)


def setup_logging() -> None:
    """File logging in ~/.local/share/liderclip/logs (never leaves the machine)."""
    try:
        log_dir = data_dir() / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)
        log_file = log_dir / "liderclip.log"
        try:
            if log_file.exists() and log_file.stat().st_size > 512 * 1024:
                backup = log_dir / "liderclip.log.1"
                if backup.exists():
                    backup.unlink()
                log_file.replace(backup)
        except OSError:
            pass
        logging.basicConfig(
            filename=str(log_file),
            level=logging.INFO,
            format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        )
    except OSError:
        logging.basicConfig(level=logging.WARNING)

    def handle_exception(exc_type, exc_value, exc_tb):  # type: ignore[no-untyped-def]
        if issubclass(exc_type, KeyboardInterrupt):
            sys.__excepthook__(exc_type, exc_value, exc_tb)
            return
        logger.error("unhandled exception:\n%s", "".join(traceback.format_exception(exc_type, exc_value, exc_tb)))

    sys.excepthook = handle_exception
    try:
        import threading

        threading.excepthook = lambda args: handle_exception(
            args.exc_type, args.exc_value, args.exc_traceback
        )
    except Exception:
        pass


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    setup_logging()

    settings = Settings()
    settings.autostart = settings.autostart and _autostart_exists()
    db_path = data_dir() / "history.db"

    if args.clear_history:
        from database import Database

        db = Database(db_path)
        removed = db.clear_all(keep_pinned=False)
        db.close()
        _purge_images(set())
        print(f"{APP_NAME}: cleared {removed} items.")
        return 0

    from PySide6.QtCore import QObject, Signal
    from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon

    from core.clipboard import ClipboardMonitor, NullBackend, detect_backend
    from database import Database
    from services.single_instance import SingleInstance, instance_name
    from ui import theme
    from ui.window import MainWindow

    instance = SingleInstance(instance_name(APP_ID))
    if args.quit:
        instance.notify("quit")
        return 0
    if instance.notify("toggle"):
        # Another LiderClip is running: it was asked to show itself.
        return 0

    app = QApplication(sys.argv[:1])
    app.setApplicationName(APP_NAME)
    app.setApplicationDisplayName(APP_NAME)
    app.setApplicationVersion(APP_VERSION)
    app.setOrganizationName(APP_NAME)
    app.setDesktopFileName(APP_ID)
    app.setQuitOnLastWindowClosed(False)

    theme.apply_theme(app, settings.theme)

    try:
        db = Database(db_path)
    except Exception:
        logger.exception("could not open database")
        from PySide6.QtWidgets import QMessageBox

        QMessageBox.critical(
            None,
            APP_NAME,
            "LiderClip could not open its local history database.\n"
            f"Location: {db_path}\nCheck the permissions and free disk space, then start LiderClip again.",
        )
        return 1

    # Automatic cleanup at launch
    db.purge_older_than(settings.auto_clear_days)
    db.trim(settings.max_items)

    backend = detect_backend()
    logger.info("clipboard backend: %s (images=%s)", backend.name, backend.supports_images)
    monitor = ClipboardMonitor(backend)
    window = MainWindow(db, settings, backend, monitor)

    # ------------------------------------------------------------- tray icon
    tray = None
    if not args.no_tray and QSystemTrayIcon.isSystemTrayAvailable():
        tray = QSystemTrayIcon(window.windowIcon(), app)
        tray.setToolTip(f"{APP_NAME} — {TAGLINE}")
        menu = QMenu()
        act_open = menu.addAction("Open LiderClip")
        act_open.triggered.connect(window.toggle_manager)
        act_settings = menu.addAction("Settings")
        act_settings.triggered.connect(window.open_settings)
        act_clear = menu.addAction("Clear history")
        act_clear.triggered.connect(lambda: window.clear_history())
        menu.addSeparator()
        act_quit = menu.addAction("Quit")
        act_quit.triggered.connect(window.quit_app)
        tray.setContextMenu(menu)

        def on_tray_activated(reason) -> None:  # type: ignore[no-untyped-def]
            if reason == QSystemTrayIcon.ActivationReason.Trigger:
                window.toggle_manager()

        tray.activated.connect(on_tray_activated)
        tray.show()
        window._tray = tray  # keep a reference
        window._tray_menu = menu

    # ------------------------------------------------- single instance server
    class _CommandBridge(QObject):
        command = Signal(str)

    command_bridge = _CommandBridge(app)

    def handle_command(command: str) -> None:
        if command == "show":
            window.show_manager()
        elif command == "quit":
            window.quit_app()
        else:
            window.toggle_manager()

    command_bridge.command.connect(handle_command)
    instance.listen(command_bridge.command.emit)

    # -------------------------------------------------------------- start up
    monitor.start()

    start_hidden = (args.minimized or settings.start_minimized) and tray is not None
    if args.toggle:
        start_hidden = False
    if start_hidden:
        window.hide()
    else:
        window.show_manager()

    if isinstance(backend, NullBackend):
        window._show_notice(backend.error)
        logger.warning(backend.error)

    cleaned = {"done": False}

    def cleanup() -> None:
        if cleaned["done"]:
            return
        cleaned["done"] = True
        try:
            if settings.clear_on_exit:
                db.clear_all(keep_pinned=False)
                _purge_images(set())
            settings.save()
            window.shutdown()
            instance.close()
            if tray is not None:
                tray.hide()
        except Exception:
            logger.exception("cleanup failed")

    app.aboutToQuit.connect(cleanup)
    logger.info("LiderClip started")
    return app.exec()


def _autostart_exists() -> bool:
    try:
        from services.autostart import autostart_file

        return autostart_file().exists()
    except Exception:
        return False


def _purge_images(keep: set[str]) -> None:
    images_dir = data_dir() / "images"
    if not images_dir.exists():
        return
    for path in images_dir.glob("*.png"):
        if str(path) not in keep:
            try:
                path.unlink()
            except OSError:
                pass


if __name__ == "__main__":
    sys.exit(main())
