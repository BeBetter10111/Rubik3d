"""Draws the quads of a DrawList."""

from __future__ import annotations

import ctypes

import numpy as np
from OpenGL import GL as gl

from ..ui.draw import ATLAS_SIZE, QUAD_FLOATS, DrawList
from .gl_utils import Program


class UiRenderer:
    def __init__(self) -> None:
        self.program = Program("ui")
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)
        self.vbo = gl.glGenBuffers(1)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        offset = 0
        for location, size in enumerate((4, 4, 4, 4, 2)):
            gl.glEnableVertexAttribArray(location)
            gl.glVertexAttribPointer(
                location, size, gl.GL_FLOAT, gl.GL_FALSE, QUAD_FLOATS * 4, ctypes.c_void_p(offset)
            )
            gl.glVertexAttribDivisor(location, 1)
            offset += size * 4
        gl.glBindVertexArray(0)

        self.texture = gl.glGenTextures(1)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        for parameter in (gl.GL_TEXTURE_MIN_FILTER, gl.GL_TEXTURE_MAG_FILTER):
            gl.glTexParameteri(gl.GL_TEXTURE_2D, parameter, gl.GL_NEAREST)

    def _upload_atlas(self, draw_list: DrawList) -> None:
        pixels = np.asarray(draw_list.atlas.image)
        gl.glPixelStorei(gl.GL_UNPACK_ALIGNMENT, 1)
        gl.glTexImage2D(
            gl.GL_TEXTURE_2D,
            0,
            gl.GL_R8,
            ATLAS_SIZE,
            ATLAS_SIZE,
            0,
            gl.GL_RED,
            gl.GL_UNSIGNED_BYTE,
            pixels,
        )
        draw_list.atlas.dirty = False

    def draw(self, draw_list: DrawList, window: tuple[float, float]) -> None:
        data = draw_list.array()
        if not len(data):
            return
        gl.glDisable(gl.GL_DEPTH_TEST)
        gl.glDisable(gl.GL_CULL_FACE)
        gl.glEnable(gl.GL_BLEND)
        gl.glBlendFunc(gl.GL_SRC_ALPHA, gl.GL_ONE_MINUS_SRC_ALPHA)
        gl.glActiveTexture(gl.GL_TEXTURE0)
        gl.glBindTexture(gl.GL_TEXTURE_2D, self.texture)
        if draw_list.atlas.dirty:
            self._upload_atlas(draw_list)
        self.program.use()
        gl.glUniform2f(gl.glGetUniformLocation(self.program.handle, "u_window"), *window)
        gl.glUniform1i(gl.glGetUniformLocation(self.program.handle, "u_atlas"), 0)
        gl.glBindVertexArray(self.vao)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STREAM_DRAW)
        gl.glDrawArraysInstanced(gl.GL_TRIANGLE_STRIP, 0, 4, len(data))
        gl.glBindVertexArray(0)
