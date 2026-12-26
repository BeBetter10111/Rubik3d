"""Native error dialog: the packaged app has no console and may have no OpenGL."""

from __future__ import annotations

import sys


def show_error(title: str, message: str) -> None:
    if sys.platform == "win32":
        import ctypes

        MB_ICONERROR, MB_SETFOREGROUND = 0x10, 0x10000
        ctypes.windll.user32.MessageBoxW(None, message, title, MB_ICONERROR | MB_SETFOREGROUND)
    elif sys.stderr is not None:
        print(f"{title}\n{message}", file=sys.stderr)
