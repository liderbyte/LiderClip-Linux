"""Tests for paste session detection, backend selection and injection.

All subprocess calls and environment values are mocked. No real key
injection happens in these tests.
"""

import os
import unittest
from unittest import mock

from services import paste


def _env(**values):
    """Patch os.environ for the paste module (clears session variables first)."""
    base = {
        "XDG_SESSION_TYPE": "",
        "WAYLAND_DISPLAY": "",
        "DISPLAY": "",
        "XDG_CURRENT_DESKTOP": "",
        "XDG_SESSION_DESKTOP": "",
        "DESKTOP_SESSION": "",
        "SWAYSOCK": "",
        "HYPRLAND_INSTANCE_SIGNATURE": "",
        "YDOTOOL_SOCKET": "",
    }
    base.update(values)
    return mock.patch.dict(os.environ, base, clear=False)


def _which(installed):
    installed = set(installed)

    def fake_which(name, *args, **kwargs):
        return f"/usr/bin/{name}" if name in installed else None

    return mock.patch.object(paste.shutil, "which", side_effect=fake_which)


class SessionDetectionTests(unittest.TestCase):
    def test_gnome_wayland(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "ubuntu:GNOME"}
        with _env(**env):
            session = paste.detect_session()
        self.assertEqual(session.session_type, "wayland")
        self.assertEqual(session.desktop, "gnome")
        self.assertIn("GNOME", session.label)

    def test_kde_wayland(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "KDE"}
        with _env(**env):
            session = paste.detect_session()
        self.assertEqual((session.session_type, session.desktop), ("wayland", "kde"))

    def test_sway(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "sway"}
        with _env(**env):
            session = paste.detect_session()
        self.assertEqual((session.session_type, session.desktop), ("wayland", "sway"))
        self.assertIn("Sway", session.label)

    def test_hyprland_by_signature(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "HYPRLAND_INSTANCE_SIGNATURE": "abc"}
        with _env(**env):
            session = paste.detect_session()
        self.assertEqual((session.session_type, session.desktop), ("wayland", "hyprland"))

    def test_other_wlroots(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "river"}
        with _env(**env):
            session = paste.detect_session()
        self.assertEqual((session.session_type, session.desktop), ("wayland", "wlroots"))

    def test_x11(self):
        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0", "XDG_CURRENT_DESKTOP": "XFCE"}
        with _env(**env):
            session = paste.detect_session()
        self.assertEqual((session.session_type, session.desktop), ("x11", "x11"))
        self.assertIn("X11", session.label)


class BackendSelectionTests(unittest.TestCase):
    def test_x11_selects_xdotool(self):
        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}
        with _env(**env), _which({"xdotool"}):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "xdotool")
        self.assertTrue(status.available)

    def test_x11_missing_xdotool_reports_dependency(self):
        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}
        with _env(**env), _which(set()):
            status = paste.describe_paste_status()
        self.assertIsNone(status.backend)
        self.assertEqual(status.missing, ("xdotool",))
        self.assertTrue(status.hint)

    def test_sway_prefers_wtype(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "sway"}
        with _env(**env), _which({"wtype", "dotool", "ydotool"}):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "wtype")

    def test_sway_falls_back_to_dotool(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "sway"}
        with _env(**env), _which({"dotool"}):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "dotool")

    def test_hyprland_selects_wtype(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "HYPRLAND_INSTANCE_SIGNATURE": "abc"}
        with _env(**env), _which({"wtype"}):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "wtype")

    def test_gnome_never_selects_wtype(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "GNOME"}
        with _env(**env), _which({"wtype"}):
            status = paste.describe_paste_status()
        self.assertIsNone(status.backend)
        self.assertIn("GNOME", status.detail)
        self.assertIn("ydotool", status.missing)

    def test_kde_never_selects_wtype(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "KDE"}
        with _env(**env), _which({"wtype", "dotool"}):
            status = paste.describe_paste_status()
        self.assertIsNone(status.backend)
        self.assertTrue(status.hint)

    def test_kde_selects_kdotool(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "KDE"}
        with _env(**env), _which({"kdotool", "wtype"}):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "kdotool")

    def test_ydotool_requires_daemon_socket(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "GNOME"}
        with _env(**env), _which({"ydotool"}), \
                mock.patch.object(paste.os.path, "exists", return_value=False):
            status = paste.describe_paste_status()
        self.assertIsNone(status.backend)
        self.assertIn("ydotool daemon", status.missing)

    def test_ydotool_used_when_daemon_ready(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-0",
               "XDG_CURRENT_DESKTOP": "GNOME"}
        with _env(**env), _which({"ydotool"}), \
                mock.patch.object(paste.os.path, "exists", return_value=True), \
                mock.patch.object(paste.os, "access", return_value=True):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "ydotool")

    def test_wlroots_prefers_wtype(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "river"}
        with _env(**env), _which({"wtype"}):
            status = paste.describe_paste_status()
        self.assertEqual(status.backend, "wtype")

    def test_missing_tools_are_listed(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "sway"}
        with _env(**env), _which(set()):
            status = paste.describe_paste_status()
        self.assertIsNone(status.backend)
        self.assertIn("wtype", status.missing)
        self.assertTrue(status.hint)

    def test_fallback_message_is_truthful(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1",
               "XDG_CURRENT_DESKTOP": "sway"}
        with _env(**env), _which(set()):
            status = paste.describe_paste_status()
        message = paste.fallback_message(status)
        self.assertTrue(message.startswith("Copied — press Ctrl+V to paste manually."))
        self.assertIn("No Wayland paste tool", message)
        self.assertNotIn("Pasted", message)


class InjectionTests(unittest.TestCase):
    def _completed(self, returncode=0, stdout=b""):
        result = mock.Mock()
        result.returncode = returncode
        result.stdout = stdout
        return result

    def test_xdotool_activates_target_then_sends_ctrl_v(self):
        calls = []

        def fake_run(args, **kwargs):
            calls.append((args, kwargs))
            if "getactivewindow" in args:
                return self._completed(stdout=b"123\n")
            return self._completed()

        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}
        with _env(**env), _which({"xdotool"}), \
                mock.patch.object(paste.subprocess, "run", side_effect=fake_run):
            self.assertTrue(paste.inject_paste("xdotool", "123"))
        commands = [args[1] for args, _ in calls]
        self.assertIn("windowactivate", commands)
        self.assertEqual(calls[-1][0][1:], ["key", "--clearmodifiers", "ctrl+v"])
        for _, kwargs in calls:
            self.assertNotIn("shell", kwargs)
            self.assertIn("timeout", kwargs)

    def test_xdotool_does_not_paste_into_wrong_window(self):
        calls = []

        def fake_run(args, **kwargs):
            calls.append(args)
            if "getactivewindow" in args:
                return self._completed(stdout=b"999\n")
            return self._completed()

        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}
        with _env(**env), _which({"xdotool"}), \
                mock.patch.object(paste.subprocess, "run", side_effect=fake_run):
            self.assertFalse(paste.inject_paste("xdotool", "123"))
        self.assertFalse(any("key" in args for args in calls))

    def test_xdotool_failed_activation_aborts(self):
        calls = []

        def fake_run(args, **kwargs):
            calls.append(args)
            return self._completed(returncode=1)

        env = {"XDG_SESSION_TYPE": "x11", "DISPLAY": ":0"}
        with _env(**env), _which({"xdotool"}), \
                mock.patch.object(paste.subprocess, "run", side_effect=fake_run):
            self.assertFalse(paste.inject_paste("xdotool", "123"))
        self.assertFalse(any("key" in args for args in calls))

    def test_wtype_command_arguments(self):
        captured = {}

        def fake_run(args, **kwargs):
            captured["args"] = args
            return self._completed()

        with _which({"wtype"}), mock.patch.object(paste.subprocess, "run", side_effect=fake_run):
            self.assertTrue(paste.inject_paste("wtype"))
        self.assertEqual(captured["args"][1:], ["-M", "ctrl", "-k", "v", "-m", "ctrl"])

    def test_ydotool_command_arguments(self):
        captured = {}

        def fake_run(args, **kwargs):
            captured["args"] = args
            return self._completed()

        with _which({"ydotool"}), mock.patch.object(paste.subprocess, "run", side_effect=fake_run):
            self.assertTrue(paste.inject_paste("ydotool"))
        self.assertEqual(captured["args"][1:], ["key", "29:1", "47:1", "47:0", "29:0"])

    def test_dotool_uses_stdin_not_shell(self):
        captured = {}

        def fake_run(args, **kwargs):
            captured["args"] = args
            captured["kwargs"] = kwargs
            return self._completed()

        with _which({"dotool"}), mock.patch.object(paste.subprocess, "run", side_effect=fake_run):
            self.assertTrue(paste.inject_paste("dotool"))
        self.assertEqual(captured["args"], ["/usr/bin/dotool"])
        self.assertEqual(captured["kwargs"]["input"], b"key ctrl+v\n")
        self.assertNotIn("shell", captured["kwargs"])

    def test_nonzero_exit_is_failure(self):
        with _which({"wtype"}), \
                mock.patch.object(paste.subprocess, "run", return_value=self._completed(1)):
            self.assertFalse(paste.inject_paste("wtype"))

    def test_missing_tool_is_failure(self):
        with _which(set()), mock.patch.object(paste.subprocess, "run") as run:
            self.assertFalse(paste.inject_paste("wtype"))
            run.assert_not_called()

    def test_timeout_is_failure(self):
        import subprocess

        with _which({"wtype"}), \
                mock.patch.object(paste.subprocess, "run", side_effect=subprocess.TimeoutExpired("wtype", 1.0)):
            self.assertFalse(paste.inject_paste("wtype"))

    def test_os_error_is_failure(self):
        with _which({"wtype"}), \
                mock.patch.object(paste.subprocess, "run", side_effect=OSError("no tool")):
            self.assertFalse(paste.inject_paste("wtype"))

    def test_unknown_tool_is_failure(self):
        self.assertFalse(paste.inject_paste("does-not-exist"))

    def test_remember_active_window_is_empty_on_wayland(self):
        env = {"XDG_SESSION_TYPE": "wayland", "WAYLAND_DISPLAY": "wayland-1", "DISPLAY": ":0"}
        with _env(**env), mock.patch.object(paste.subprocess, "run") as run:
            self.assertEqual(paste.remember_active_window(), "")
            run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
