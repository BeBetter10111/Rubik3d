"""Draws the cube. Reads state only, never changes it."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from OpenGL import GL as gl

from ..core.cube import NORMALS, SOLVED_FACELETS, STICKERS, Cube
from .camera import Camera, Viewport
from .gl_utils import InstancedMesh, Program
from .mesh import BODY_SIZE, rounded_box, sticker_plate

PALETTES: dict[str, dict[str, str]] = {
    "standard": {
        "U": "#F5F5F5",
        "D": "#FFD500",
        "F": "#009B48",
        "B": "#0046AD",
        "R": "#B71234",
        "L": "#FF5800",
    },
    # Based on the Okabe-Ito set, with clearly different lightness for each pair.
    "colorblind": {
        "U": "#FFFFFF",
        "D": "#F0E442",
        "F": "#009E73",
        "B": "#0050A0",
        "R": "#7A1F5C",
        "L": "#F2A65A",
    },
}
BODY_COLOR = (0.045, 0.045, 0.05)


@dataclass(frozen=True)
class LayerOffset:
    """Extra visual rotation, in radians about a positive axis, of some layers."""

    axis: int
    layers: tuple[int, ...]
    angle: float


def rotation_matrix(axis: int, angle: float) -> np.ndarray:
    b, c = (axis + 1) % 3, (axis + 2) % 3
    matrix = np.eye(3)
    matrix[b, b] = matrix[c, c] = np.cos(angle)
    matrix[c, b] = np.sin(angle)
    matrix[b, c] = -np.sin(angle)
    return matrix


def cubie_models(cube: Cube, offset: LayerOffset | None) -> np.ndarray:
    models = np.zeros((26, 4, 4))
    models[:, :3, :3] = cube.rot
    models[:, :3, 3] = cube.pos
    models[:, 3, 3] = 1
    if offset is not None:
        extra = np.eye(4)
        extra[:3, :3] = rotation_matrix(offset.axis, offset.angle)
        mask = np.isin(cube.pos[:, offset.axis], offset.layers)
        models[mask] = extra @ models[mask]
    return models


def _sticker_frame(normal: tuple[int, int, int]) -> np.ndarray:
    z = np.array(normal, dtype=float)
    x = np.array([0.0, 0.0, 1.0]) if normal[1] else np.array([0.0, 1.0, 0.0])
    frame = np.eye(4)
    frame[:3, :3] = np.column_stack([x, np.cross(z, x), z])
    frame[:3, 3] = z * BODY_SIZE / 2
    return frame


def _rgb(color: str) -> list[float]:
    return [int(color[i : i + 2], 16) / 255 for i in (1, 3, 5)]


class Renderer:
    def __init__(self) -> None:
        self.body_program = Program("body")
        self.sticker_program = Program("sticker")
        self.background_program = Program("background")
        self.background_vao = gl.glGenVertexArrays(1)
        self.body = InstancedMesh(*rounded_box(), 26)
        self.sticker = InstancedMesh(*sticker_plate(), 54)
        self.sticker_cubies = np.array([cubie for cubie, _ in STICKERS])
        frames = {normal: _sticker_frame(normal) for normal in NORMALS.values()}
        self.sticker_frames = np.array([frames[normal] for _, normal in STICKERS])
        self.palette_name = ""
        self.set_palette("standard")

    def set_palette(self, name: str) -> None:
        if name != self.palette_name:
            self.palette_name = name
            self.colors = np.array([_rgb(PALETTES[name][face]) for face in SOLVED_FACELETS])

    def draw(
        self,
        cube: Cube,
        offset: LayerOffset | None,
        camera: Camera,
        viewport: Viewport,
        framebuffer: tuple[int, int],
        glow_layer: tuple[int, tuple[int, ...]] | None = None,
        glow: float = 0.0,
    ) -> None:
        gl.glViewport(0, 0, *framebuffer)
        gl.glDisable(gl.GL_SCISSOR_TEST)
        gl.glDisable(gl.GL_BLEND)
        gl.glClear(gl.GL_COLOR_BUFFER_BIT | gl.GL_DEPTH_BUFFER_BIT)

        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_CULL_FACE)
        self.background_program.use()
        gl.glBindVertexArray(self.background_vao)
        gl.glDrawArrays(gl.GL_TRIANGLES, 0, 3)

        gl.glEnable(gl.GL_DEPTH_TEST)
        gl.glEnable(gl.GL_CULL_FACE)
        models = cubie_models(cube, offset)
        cubie_glow = np.zeros(26)
        if glow_layer is not None:
            axis, layers = glow_layer
            cubie_glow[np.isin(cube.pos[:, axis], layers)] = glow
        view_projection = camera.view_projection(viewport)
        for program in (self.body_program, self.sticker_program):
            program.use()
            program.set_matrix("u_view_proj", view_projection)
            program.set_vec3("u_eye", camera.eye)
            program.set_vec3("u_light", camera.light)
        self.body_program.use()
        self.body.draw(models, np.tile(BODY_COLOR, (26, 1)), cubie_glow)
        self.sticker_program.use()
        self.sticker.draw(
            models[self.sticker_cubies] @ self.sticker_frames,
            self.colors,
            cubie_glow[self.sticker_cubies],
        )
