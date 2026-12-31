# Manual test guide: Paste on Wayland and X11

Automated tests mock all input tools (`python3 -m unittest discover -s tests -v`).
They prove the selection, fallback and failure logic. They do not prove that a
compositor delivers synthetic keys. Use this guide to test on a real desktop.

For each test:

1. Start LiderClip. Open **Settings → Paste** and note the detected session,
   active backend, availability and missing dependencies.
2. Open a text editor (for example a terminal, gedit or Kate) and put the cursor
   in a text field. LiderClip must NOT be the focused window.
3. Open LiderClip with your shortcut, hover a text card, click the Paste button.
4. Check that the exact text appears in the editor, LiderClip hides, and the
   notice says "Pasted into active application".
5. Copy the same text twice to check that the clipboard monitor does not save a
   duplicate entry from the paste.
6. Fault test: remove the tool or block the socket, restart LiderClip, click
   Paste again. Check that the text is still on the clipboard (test with
   `Ctrl+V` manually) and the notice says "Copied — press Ctrl+V to paste
   manually" plus the reason. There must be no "Pasted" notice.

## X11

- Session label: `X11 (<desktop>)`.
- Backend: `xdotool`. Install it with your package manager.
- LiderClip remembers the active X11 window before it opens and activates that
  window again before sending `Ctrl+V`. If activation fails or the focused
  window changes, LiderClip does not send the key and shows the fallback.
- Tested in this environment: X11 with XFCE, mocked injection only. Live
  injection must be checked by hand.
- Missing tool test: uninstall or hide `xdotool`, restart LiderClip. Settings
  shows `xdotool` under Missing dependencies.

## Sway (Wayland)

- Session label: `Wayland (Sway)`. Detected through `XDG_CURRENT_DESKTOP` or
  `SWAYSOCK`.
- Preferred backend: `wtype`. Install with your distribution package manager.
- If `wtype` is missing, LiderClip tries `dotool`, then `ydotool` (only with a
  ready daemon socket).
- Known limitation: Wayland does not allow normal apps to read the focused
  window. LiderClip hides and lets Sway return focus to the previous window. It
  cannot verify the target window.
- Status: not tested on a real Sway session in this repository.

## Hyprland (Wayland)

- Session label: `Wayland (Hyprland)`. Detected through
  `HYPRLAND_INSTANCE_SIGNATURE` or `XDG_CURRENT_DESKTOP`.
- Preferred backend: `wtype`. If the compositor rejects the virtual keyboard
  device, `wtype` exits with an error and LiderClip shows the manual fallback.
  Then try `dotool` or `ydotool`.
- Known limitation: same focus limitation as Sway.
- Status: not tested on a real Hyprland session in this repository.

## KDE Plasma Wayland

- Session label: `Wayland (KDE Plasma)`.
- `wtype` and `dotool` are not tried: Plasma blocks them.
- Backend order: `kdotool` (uses KWin scripting), then `ydotool` (only with a
  ready daemon socket).
- If neither is usable, Settings shows "Not available", lists the missing tool
  and shows setup help.
- Status: not tested on a real Plasma session in this repository. Test both
  `kdotool` and `ydotool` by hand before relying on them.

## GNOME Wayland

- Session label: `Wayland (GNOME)`.
- `wtype` and `dotool` are not tried: GNOME blocks them.
- Only `ydotool` can work, and only when `ydotoold` runs and the socket is
  writable by your user. This needs uinput access; configure it yourself.
  LiderClip never asks for root and never changes udev rules.
- Without `ydotool`, Settings shows "Not available" and the Paste button copies
  the text and shows the manual fallback. This is expected behavior.
- Status: not tested on a real GNOME session in this repository.

## What to report

If a compositor fails, record:

- Output of **Settings → Paste** (session and backend).
- The compositor version.
- Whether the tool works from a terminal, for example
  `wtype -M ctrl -k v -m ctrl` or `kdotool key ctrl+v`.
- The notice text shown by LiderClip.

Never paste clipboard content into a bug report.
