"""Shader and buffer helpers. Matrices are row-major with column vectors everywhere else."""

from __future__ import annotations

import ctypes

import numpy as np
from OpenGL import GL as gl

from ..resources import resource_path

INSTANCE_FLOATS = 20  # mat4 model, vec3 color, float glow


class ShaderError(RuntimeError):
    pass


def gl_matrices(matrices: np.ndarray) -> np.ndarray:
    """The only place where matrices are transposed to OpenGL's column-major layout."""
    return np.ascontiguousarray(np.swapaxes(matrices, -1, -2), dtype=np.float32)


def _log_text(log: bytes | str) -> str:
    return log.decode(errors="replace") if isinstance(log, bytes) else str(log)


def _compile(kind: int, name: str) -> int:
    shader = gl.glCreateShader(kind)
    gl.glShaderSource(shader, resource_path(f"shaders/{name}").read_text(encoding="utf-8"))
    gl.glCompileShader(shader)
    if not gl.glGetShaderiv(shader, gl.GL_COMPILE_STATUS):
        raise ShaderError(f"Compile {name} failed:\n{_log_text(gl.glGetShaderInfoLog(shader))}")
    return shader


class Program:
    def __init__(self, name: str) -> None:
        shaders = [
            _compile(gl.GL_VERTEX_SHADER, f"{name}.vert"),
            _compile(gl.GL_FRAGMENT_SHADER, f"{name}.frag"),
        ]
        self.handle = gl.glCreateProgram()
        for shader in shaders:
            gl.glAttachShader(self.handle, shader)
        gl.glLinkProgram(self.handle)
        if not gl.glGetProgramiv(self.handle, gl.GL_LINK_STATUS):
            log = _log_text(gl.glGetProgramInfoLog(self.handle))
            raise ShaderError(f"Link {name} failed:\n{log}")
        for shader in shaders:
            gl.glDeleteShader(shader)

    def use(self) -> None:
        gl.glUseProgram(self.handle)

    def set_matrix(self, name: str, matrix: np.ndarray) -> None:
        location = gl.glGetUniformLocation(self.handle, name)
        gl.glUniformMatrix4fv(location, 1, gl.GL_FALSE, gl_matrices(matrix))

    def set_vec3(self, name: str, value: np.ndarray) -> None:
        location = gl.glGetUniformLocation(self.handle, name)
        gl.glUniform3f(location, *(float(v) for v in value))


class InstancedMesh:
    """Indexed mesh (position + normal) with a dynamic per-instance buffer."""

    def __init__(self, vertices: np.ndarray, indices: np.ndarray, max_instances: int) -> None:
        self.index_count = len(indices)
        self.vao = gl.glGenVertexArrays(1)
        gl.glBindVertexArray(self.vao)

        vbo, self.instances, ebo = gl.glGenBuffers(3)
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, vbo)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, vertices.nbytes, vertices, gl.GL_STATIC_DRAW)
        for location in (0, 1):
            self._attribute(location, 3, 24, location * 12)

        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.instances)
        stride = INSTANCE_FLOATS * 4
        gl.glBufferData(gl.GL_ARRAY_BUFFER, max_instances * stride, None, gl.GL_STREAM_DRAW)
        # A mat4 attribute occupies four consecutive vec4 locations.
        for column in range(4):
            self._attribute(2 + column, 4, stride, column * 16, divisor=1)
        self._attribute(6, 3, stride, 64, divisor=1)
        self._attribute(7, 1, stride, 76, divisor=1)

        gl.glBindBuffer(gl.GL_ELEMENT_ARRAY_BUFFER, ebo)
        gl.glBufferData(gl.GL_ELEMENT_ARRAY_BUFFER, indices.nbytes, indices, gl.GL_STATIC_DRAW)
        gl.glBindVertexArray(0)

    @staticmethod
    def _attribute(location: int, size: int, stride: int, offset: int, divisor: int = 0) -> None:
        gl.glEnableVertexAttribArray(location)
        gl.glVertexAttribPointer(
            location, size, gl.GL_FLOAT, gl.GL_FALSE, stride, ctypes.c_void_p(offset)
        )
        gl.glVertexAttribDivisor(location, divisor)

    def draw(self, models: np.ndarray, colors: np.ndarray, glow: np.ndarray) -> None:
        count = len(models)
        data = np.empty((count, INSTANCE_FLOATS), dtype=np.float32)
        data[:, :16] = gl_matrices(models).reshape(count, 16)
        data[:, 16:19] = colors
        data[:, 19] = glow
        gl.glBindBuffer(gl.GL_ARRAY_BUFFER, self.instances)
        gl.glBufferData(gl.GL_ARRAY_BUFFER, data.nbytes, data, gl.GL_STREAM_DRAW)
        gl.glBindVertexArray(self.vao)
        gl.glDrawElementsInstanced(
            gl.GL_TRIANGLES, self.index_count, gl.GL_UNSIGNED_INT, None, count
        )
        gl.glBindVertexArray(0)
