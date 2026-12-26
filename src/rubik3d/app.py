"""Main loop: connects input, session, animator, renderer, solver and storage."""

from __future__ import annotations

import logging
import time
from enum import Enum, auto
from math import sin
from pathlib import Path

import glfw
import numpy as np
from OpenGL import GL as gl
from PIL import Image

from .core.moves import Move, parse_sequence
from .core.session import Act, Action, Mode, Session, State
from .input.drag import LayerDrag
from .input.keyboard import Command, translate_key
from .input.picking import mouse_ray, pick
from .render.animator import Animator
from .render.camera import Camera, Viewport
from .render.renderer import Renderer
from .render.ui_renderer import UiRenderer
from .resources import resource_path
from .solver.path import SolutionPath
from .solver.worker import SolverClient, Status
from .storage import Stats, Storage
from .ui import strings as tr
from .ui.panels import Gui, Popup

MIN_SIZE = (900, 600)
MAX_FRAME_SECONDS = 0.1


class OpenGLUnavailable(RuntimeError):
    """Carries the OpenGL version that was found."""


class Purpose(Enum):
    HINT = auto()
    SOLVE = auto()


def _probe_gl_version() -> str:
    """Version offered by the driver when a 3.3 context cannot be created."""
    glfw.default_window_hints()
    glfw.window_hint(glfw.VISIBLE, False)
    window = glfw.create_window(64, 64, "", None, None)
    if not window:
        return tr.UNKNOWN_VERSION
    glfw.make_context_current(window)
    version = gl.glGetString(gl.GL_VERSION)
    glfw.destroy_window(window)
    return version.decode(errors="replace") if version else tr.UNKNOWN_VERSION


def create_window(width: int, height: int):
    if not glfw.init():
        raise OpenGLUnavailable(tr.UNKNOWN_VERSION)
    for samples in (4, 0):
        glfw.default_window_hints()
        glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
        glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
        glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
        glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, True)
        glfw.window_hint(glfw.SCALE_TO_MONITOR, True)
        glfw.window_hint(glfw.SAMPLES, samples)
        window = glfw.create_window(width, height, tr.APP_NAME, None, None)
        if window:
            return window
        logging.warning("No window with %d samples: %s", samples, glfw.get_error())
    raise OpenGLUnavailable(_probe_gl_version())


class App:
    def __init__(self, data_dir: Path, debug: bool = False) -> None:
        self.debug = debug
        self.storage = Storage(data_dir)
        self.settings = self.storage.load_settings()
        self.stats = self.storage.load_stats()
        self.session = Session()
        self.session.free = self.storage.load_board()
        self.camera = Camera()
        self.animator = Animator(self._execute)

        try:
            self.window = create_window(self.settings.window_width, self.settings.window_height)
        except OpenGLUnavailable:
            glfw.terminate()
            raise
        glfw.make_context_current(self.window)
        glfw.swap_interval(1)
        self.dpi_scale = glfw.get_window_content_scale(self.window)[0] or 1.0
        glfw.set_window_size_limits(
            self.window,
            *(round(v * self.dpi_scale) for v in MIN_SIZE),
            glfw.DONT_CARE,
            glfw.DONT_CARE,
        )
        with Image.open(resource_path("icon.ico")) as icon:
            glfw.set_window_icon(self.window, 1, icon.convert("RGBA"))
        logging.info("OpenGL %s", gl.glGetString(gl.GL_VERSION))
        self.renderer = Renderer()
        self.ui_renderer = UiRenderer()
        self.gui = Gui(self)

        self.drag: LayerDrag | None = None
        self.orbiting: int | None = None  # mouse button that is moving the camera
        self.cursor = (0.0, 0.0)
        self.hint: Move | None = None
        self.path: SolutionPath | None = None
        self.purpose: Purpose | None = None  # why the solver is running
        self.message = ""
        self.message_until = 0.0
        self.windowed_rect: tuple[int, int, int, int] | None = None
        self.fps = 0.0
        self.new_record = False
        self._set_callbacks()
        self.solver = SolverClient(data_dir)

    # Window and input

    def _set_callbacks(self) -> None:
        glfw.set_key_callback(self.window, self._on_key)
        glfw.set_mouse_button_callback(self.window, self._on_mouse_button)
        glfw.set_cursor_pos_callback(self.window, self._on_cursor)
        glfw.set_scroll_callback(self.window, self._on_scroll)
        glfw.set_window_focus_callback(self.window, self._on_focus)
        glfw.set_window_content_scale_callback(self.window, self._on_content_scale)

    def viewport(self) -> Viewport:
        width, height = glfw.get_window_size(self.window)
        self.gui.update_scale()
        return self.gui.viewport(max(width, 1), max(height, 1))

    def _on_content_scale(self, _window, scale: float, _y: float) -> None:
        self.dpi_scale = scale or 1.0

    def _on_key(self, _window, key: int, _scancode: int, action: int, mods: int) -> None:
        translated = translate_key(key, action, mods)
        if self.gui.modal:
            if translated is Command.ESCAPE:
                self.gui.close_top()
            elif translated is Command.SPACE and self.gui.popup is Popup.RESULT:
                self.gui.ask_new_game()
            return
        if isinstance(translated, Move):
            self.turn(translated)
        elif translated is not None:
            self._run_command(translated)

    def _run_command(self, command: Command) -> None:
        if command is Command.UNDO:
            self.undo()
        elif command is Command.REDO:
            self.redo()
        elif command is Command.HINT:
            self.request_hint()
        elif command is Command.HOME:
            self.camera.reset()
        elif command is Command.FULLSCREEN:
            self.toggle_fullscreen()
        elif command is Command.SPACE:
            if self.session.mode is Mode.FREE:
                self.scramble()
            else:
                self.gui.ask_new_game()
        elif command is Command.ESCAPE:
            self.stop_auto()

    def _on_mouse_button(self, _window, button: int, action: int, _mods: int) -> None:
        if action == glfw.RELEASE:
            if button == glfw.MOUSE_BUTTON_LEFT:
                self.gui.ui.release()
            if button == self.orbiting:
                self.orbiting = None
            if button == glfw.MOUSE_BUTTON_LEFT and self.drag is not None:
                self._release_drag()
            return
        if self.drag is not None or self.orbiting is not None:
            return
        self.cursor = glfw.get_cursor_pos(self.window)
        if self.gui.ui.captures(*self.cursor):
            if button == glfw.MOUSE_BUTTON_LEFT:
                self.gui.ui.press()
            return
        if button == glfw.MOUSE_BUTTON_RIGHT:
            self.orbiting = button
        elif button == glfw.MOUSE_BUTTON_LEFT:
            viewport = self.viewport()
            hit = pick(*mouse_ray(self.camera, viewport, *self.cursor))
            if hit is None:
                self.orbiting = button
            elif not self.animator.busy and self.session.can(Act.TURN):
                self.drag = LayerDrag(
                    hit,
                    self.cursor,
                    self.camera,
                    viewport,
                    self.dpi_scale,
                    self.settings.mouse_sensitivity,
                )

    def _on_cursor(self, _window, x: float, y: float) -> None:
        dx, dy = x - self.cursor[0], y - self.cursor[1]
        self.cursor = (x, y)
        if self.orbiting is not None:
            self.camera.orbit(
                dx / self.dpi_scale, dy / self.dpi_scale, self.settings.mouse_sensitivity
            )
        elif self.drag is not None:
            self.drag.move(x, y, time.perf_counter())

    def _on_scroll(self, _window, _dx: float, dy: float) -> None:
        if self.gui.ui.captures(*self.cursor):
            self.gui.ui.wheel(dy)
        elif self.drag is None:
            self.camera.zoom(dy)

    def _on_focus(self, _window, focused: int) -> None:
        if not focused:
            self.orbiting = None
            self.gui.ui.cancel()
            self.cancel_drag()

    def cancel_drag(self) -> None:
        """Let the dragged layer return to where it was."""
        if self.drag is not None:
            offset, self.drag = self.drag.offset, None
            if offset is not None:
                self.animator.settle(offset)

    def _release_drag(self) -> None:
        assert self.drag is not None
        move, remaining = self.drag.release(time.perf_counter())
        if move is not None and self._execute(Action.of(move)) is None:
            self.cancel_drag()
            return
        self.drag = None
        if remaining is not None:
            self.animator.settle(remaining)

    def toggle_fullscreen(self) -> None:
        if self.windowed_rect is not None:
            glfw.set_window_monitor(self.window, None, *self.windowed_rect, glfw.DONT_CARE)
            self.windowed_rect = None
            return
        position = glfw.get_window_pos(self.window)
        self.windowed_rect = (*position, *glfw.get_window_size(self.window))
        monitor = glfw.get_primary_monitor()
        mode = glfw.get_video_mode(monitor)
        glfw.set_window_monitor(
            self.window, monitor, 0, 0, mode.size.width, mode.size.height, mode.refresh_rate
        )
        glfw.swap_interval(1)

    # Actions

    def turn(self, move: Move) -> None:
        action = Action.of(move)
        if self.session.can(action.kind):
            self._enqueue(action)

    def undo(self) -> None:
        # Not checked here: the move to undo may still be waiting in the queue.
        if self.session.state is State.FREE:
            self._enqueue(Action(Act.UNDO))

    def redo(self) -> None:
        if self.session.state is State.FREE:
            self._enqueue(Action(Act.REDO))

    def _enqueue(self, action: Action) -> None:
        if self.drag is None:
            self.animator.push(action)

    def _execute(self, action: Action) -> Move | None:
        had_result = self.session.result
        move = self.session.execute(action)
        if move is None:
            return None
        self.hint = None
        if self.purpose is not None:
            self.cancel_solver()
            self.notify(tr.CUBE_CHANGED)
        if self.session.result is not None and had_result is None:
            self._game_finished()
        return move

    def _game_finished(self) -> None:
        self.animator.queue.clear()
        self.new_record = self.stats.add(self.session.result)
        self.storage.save_stats(self.stats)
        self.gui.confirm = None  # it asked about leaving a game that is now over
        self.gui.popup = Popup.RESULT

    def clear_stats(self) -> None:
        self.stats = Stats()
        self.storage.save_stats(self.stats)

    def _cube_replaced(self) -> None:
        self.cancel_solver()
        self.animator.clear()
        self.drag = None
        self.hint = None
        self.path = None

    def scramble(self) -> None:
        if self.session.scramble():
            self._cube_replaced()

    def reset(self) -> None:
        if self.session.reset():
            self._cube_replaced()

    def new_game(self) -> None:
        if self.session.new_game(self.settings.inspection):
            self._cube_replaced()

    def set_mode(self, mode: Mode) -> None:
        if mode is not self.session.mode:
            self.session.set_mode(mode)
            self._cube_replaced()

    def notify(self, message: str) -> None:
        self.message = message
        self.message_until = time.perf_counter() + 4

    @property
    def message_visible(self) -> bool:
        return time.perf_counter() < self.message_until

    # Solver

    def request_hint(self) -> None:
        self._request(Purpose.HINT, Act.HINT)

    def request_solve(self) -> None:
        self._request(Purpose.SOLVE, Act.SOLVE)

    def _request(self, purpose: Purpose, act: Act) -> None:
        if not self.session.can(act) or self.drag is not None:
            return
        self.purpose = purpose
        facelets = self.session.cube.facelets()
        if self.path is not None and self.path.next_move(facelets) is not None:
            self._use_path()
        elif self.solver.pending != facelets:
            self.solver.submit(facelets)

    def cancel_solver(self) -> None:
        self.purpose = None
        self.solver.cancel()

    def _poll_solver(self) -> None:
        result = self.solver.poll()
        if result is None or result.facelets != self.session.cube.facelets():
            return
        if result.status is Status.OK:
            try:
                self.path = SolutionPath(self.session.cube, result.moves)
            except ValueError:
                logging.error("Wrong solution for %s: %s", result.facelets, result.moves)
            else:
                self._use_path()
                return
        self.purpose = None
        timed_out = result.status is Status.TIMEOUT
        self.notify(tr.SOLVER_TIMEOUT if timed_out else tr.SOLVER_ERROR)

    def _use_path(self) -> None:
        assert self.path is not None
        purpose, self.purpose = self.purpose, None
        move = self.path.next_move(self.session.cube.facelets())
        if purpose is Purpose.HINT:
            self.hint = move
        elif purpose is Purpose.SOLVE and move is not None:
            self.hint = None
            self.animator.queue.clear()
            self.session.start_auto(self.path.remaining(self.session.cube.facelets()))

    def set_paused(self, paused: bool) -> None:
        self.session.paused = paused
        if paused:
            self.animator.queue.clear()

    def step_auto(self) -> None:
        action = self.session.next_auto()
        if action is not None and not self.animator.busy:
            self.animator.push(action)

    def stop_auto(self) -> None:
        if self.session.state is State.AUTO_SOLVING:
            self.session.stop_auto()
            self.animator.queue.clear()

    # Frame

    def update(self, dt: float) -> None:
        self.session.tick()
        self._poll_solver()
        if self.session.state is State.AUTO_SOLVING and not self.session.paused:
            self.step_auto()
        self.animator.quarter_seconds = self.settings.turn_ms / 1000
        if self.drag is None:
            self.animator.update(dt)

    def draw(self) -> None:
        self.renderer.set_palette(self.settings.palette)
        offset = self.drag.offset if self.drag is not None else self.animator.offset
        glow_layer = (self.hint.axis, self.hint.layers) if self.hint is not None else None
        viewport = self.viewport()
        self.renderer.draw(
            self.session.cube,
            offset,
            self.camera,
            viewport,
            glfw.get_framebuffer_size(self.window),
            glow_layer,
            0.6 + 0.4 * sin(time.perf_counter() * 5),
        )
        self.gui.frame(viewport)
        self.ui_renderer.draw(self.gui.ui.draw, (viewport.width, viewport.height))

    def run(self) -> None:
        last = time.perf_counter()
        while not glfw.window_should_close(self.window):
            if glfw.get_window_attrib(self.window, glfw.ICONIFIED):
                glfw.wait_events_timeout(0.1)
            else:
                glfw.poll_events()
            now = time.perf_counter()
            elapsed, last = now - last, now
            if elapsed > 0:
                self.fps += (1 / elapsed - self.fps) * 0.05
            self.update(min(elapsed, MAX_FRAME_SECONDS))
            if glfw.get_window_attrib(self.window, glfw.ICONIFIED):
                continue
            self.draw()
            glfw.swap_buffers(self.window)

    def save(self) -> None:
        if self.windowed_rect is not None:
            width, height = self.windowed_rect[2:]
        else:
            width, height = glfw.get_window_size(self.window)
        if width and height:  # both are 0 while minimized
            self.settings.window_width = round(width / self.dpi_scale)
            self.settings.window_height = round(height / self.dpi_scale)
        self.storage.save_settings(self.settings)
        self.storage.save_board(self.session.free)

    def close(self) -> None:
        self.save()
        self.solver.close()
        glfw.terminate()

    def screenshot(self) -> Image.Image:
        """Read the back buffer: call after draw() and before swapping."""
        width, height = glfw.get_framebuffer_size(self.window)
        gl.glPixelStorei(gl.GL_PACK_ALIGNMENT, 1)
        pixels = gl.glReadPixels(0, 0, width, height, gl.GL_RGB, gl.GL_UNSIGNED_BYTE)
        image = np.frombuffer(pixels, dtype=np.uint8).reshape(height, width, 3)[::-1]
        return Image.fromarray(image.copy())


def smoke_test(data_dir: Path, output: Path) -> None:
    """Exercise window, shaders, animation and the solver process, then save a screenshot."""
    app = App(data_dir)
    try:
        app.settings.turn_ms = 50
        sequence = parse_sequence("R U R' U'")
        for move in sequence:
            app.turn(move)
        for _ in range(30):
            glfw.poll_events()
            app.update(1 / 60)
            app.draw()
            glfw.swap_buffers(app.window)
        if app.animator.busy or app.session.history.done != sequence:
            raise RuntimeError("Moves were not all played")
        app.solver.submit(app.session.cube.facelets())
        deadline = time.monotonic() + 60
        while (result := app.solver.poll()) is None:
            if time.monotonic() > deadline:
                raise RuntimeError("No answer from the solver process")
            time.sleep(0.01)
        if result.status is not Status.OK:
            raise RuntimeError(f"Solver failed: {result.status}")
        SolutionPath(app.session.cube, result.moves)
        app.draw()
        app.screenshot().save(output)
    finally:
        app.close()
