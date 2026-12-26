"""Key bindings. Works on GLFW key codes, so input methods such as Unikey do not interfere."""

from __future__ import annotations

from enum import Enum, auto

import glfw

from ..core.moves import Move


class Command(Enum):
    UNDO = auto()
    REDO = auto()
    SPACE = auto()
    HINT = auto()
    HOME = auto()
    FULLSCREEN = auto()
    ESCAPE = auto()


TURN_KEYS = {getattr(glfw, f"KEY_{letter}"): letter for letter in "UDLRFBMES"}
TURN_KEYS |= {getattr(glfw, f"KEY_{letter}"): letter.lower() for letter in "XYZ"}
COMMAND_KEYS = {
    glfw.KEY_SPACE: Command.SPACE,
    glfw.KEY_H: Command.HINT,
    glfw.KEY_HOME: Command.HOME,
    glfw.KEY_F11: Command.FULLSCREEN,
    glfw.KEY_ESCAPE: Command.ESCAPE,
}
CTRL_KEYS = {glfw.KEY_Z: Command.UNDO, glfw.KEY_Y: Command.REDO}


def translate_key(key: int, action: int, mods: int) -> Move | Command | None:
    if action != glfw.PRESS or mods & (glfw.MOD_ALT | glfw.MOD_SUPER):
        return None
    if mods & glfw.MOD_CONTROL:
        return CTRL_KEYS.get(key)
    if key in TURN_KEYS:
        return Move(TURN_KEYS[key], -1 if mods & glfw.MOD_SHIFT else 1)
    return COMMAND_KEYS.get(key)
