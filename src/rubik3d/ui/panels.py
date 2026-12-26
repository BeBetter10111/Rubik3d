"""Layout of the whole interface: bar, side panel, timer, status card and popups."""

from __future__ import annotations

from datetime import datetime
from enum import Enum, auto
from math import ceil
from typing import TYPE_CHECKING

import glfw
import numpy as np

from ..core.cube import NORMALS
from ..core.session import Act, Mode, State
from ..input.picking import project
from ..render.camera import Viewport
from . import strings as tr
from . import theme
from .draw import Rect, text_width
from .toolkit import Style, Ui

if TYPE_CHECKING:
    from ..app import App

MOVES_PER_ROW = 6


class Popup(Enum):
    RESULT = auto()
    SETTINGS = auto()
    STATS = auto()
    HELP = auto()


class Confirm(Enum):
    MODE_FREE = auto()
    NEW_GAME = auto()
    CLEAR_STATS = auto()


class Gui:
    def __init__(self, app: App) -> None:
        self.app = app
        self.ui = Ui()
        self.popup: Popup | None = None
        self.confirm: Confirm | None = None
        self._moves_scroll = 0.0
        self._moves_seen: tuple[int, int] = (0, 0)
        self._stats_scroll = 0.0

    @property
    def modal(self) -> bool:
        return self.popup is not None or self.confirm is not None

    def close_top(self) -> bool:
        """Close the front popup; False when none is open."""
        if self.confirm is not None:
            self.confirm = None
        elif self.popup is not None:
            self.popup = None
        else:
            return False
        return True

    def update_scale(self) -> None:
        self.ui.scale = self.app.dpi_scale * self.app.settings.font_size / theme.BASE_FONT

    def viewport(self, width: float, height: float) -> Viewport:
        """The cube is centered in what the panels leave free."""
        ui = self.ui
        panel = ui.px(theme.PANEL_WIDTH) if self.app.settings.panel_open else 0
        top = ui.px(theme.BAR_HEIGHT)
        if self.app.session.mode is Mode.TIMED:
            top += ui.px(theme.TIMER_HEIGHT)
        bottom = ui.px(theme.STATUS_HEIGHT)
        free_width = max(width - panel, 1)
        return Viewport(width, height, 0, top, free_width, max(height - top - bottom, 1))

    def frame(self, viewport: Viewport) -> None:
        ui = self.ui
        ui.begin(viewport.width, viewport.height, ui.scale, self.app.cursor)
        ui.interactive = not self.modal
        if self.app.settings.face_labels:
            self._face_labels(viewport)
        if self.app.session.mode is Mode.TIMED:
            self._timer(viewport)
        self._status(viewport)
        if self.app.settings.panel_open:
            self._side_panel()
        self._bar()
        if self.app.debug:
            y = ui.height - ui.px(24)
            ui.label(ui.px(8), y, f"{self.app.fps:.0f} FPS", theme.SMALL, theme.MUTED)
        if self.popup is not None:
            ui.interactive = self.confirm is None
            self._dim()
            {
                Popup.RESULT: self._result,
                Popup.SETTINGS: self._settings,
                Popup.STATS: self._stats,
                Popup.HELP: self._help,
            }[self.popup]()
        if self.confirm is not None:
            ui.interactive = True
            self._dim()
            self._confirm(self.confirm)
        ui.end()

    # Main screen

    def _bar(self) -> None:
        ui, app = self.ui, self.app
        height, pad, row = ui.px(theme.BAR_HEIGHT), ui.px(theme.PADDING), ui.px(theme.ROW)
        bar = Rect(0, 0, ui.width, height)
        ui.region(bar)
        ui.panel(bar, theme.BAR)
        y = (height - row) / 2
        current = 0 if app.session.mode is Mode.FREE else 1
        names = [tr.MODE_FREE, tr.MODE_TIMED]
        chosen = ui.segments("mode", Rect(pad, y, ui.px(210), row), names, current)
        if chosen != current:
            self.choose_mode(Mode.FREE if chosen == 0 else Mode.TIMED)

        x = ui.width - pad
        icon = tr.HIDE_PANEL if app.settings.panel_open else tr.SHOW_PANEL
        x -= row
        if ui.button("panel", Rect(x, y, row, row), icon, size=24):
            app.settings.panel_open = not app.settings.panel_open
        for name, popup in (
            (tr.HELP, Popup.HELP),
            (tr.SETTINGS, Popup.SETTINGS),
            (tr.STATS, Popup.STATS),
        ):
            x -= ui.px(110) + ui.px(theme.GAP)
            if ui.button(name, Rect(x, y, ui.px(110), row), name):
                self.popup = popup
                self._stats_scroll = 0.0

    def choose_mode(self, mode: Mode) -> None:
        if mode is self.app.session.mode:
            return
        if self.app.session.in_game:
            self.confirm = Confirm.MODE_FREE
        else:
            self.app.set_mode(mode)

    def ask_new_game(self) -> None:
        if self.app.session.in_game:
            self.confirm = Confirm.NEW_GAME
        else:
            self.popup = None
            self.app.new_game()

    def _reason(self, act: Act) -> str:
        blocked = self.app.session.blocked(act)
        if blocked is not None:
            return tr.BLOCKED[blocked]
        if act in (Act.HINT, Act.SOLVE) and self.app.purpose is not None:
            return tr.BUSY_SOLVING
        return ""

    def _side_panel(self) -> None:
        ui, app = self.ui, self.app
        pad, gap, row = ui.px(theme.PADDING), ui.px(theme.GAP), ui.px(theme.ROW)
        top = ui.px(theme.BAR_HEIGHT)
        panel = Rect(
            ui.width - ui.px(theme.PANEL_WIDTH), top, ui.px(theme.PANEL_WIDTH), ui.height - top
        )
        ui.region(panel)
        ui.panel(panel, theme.PANEL)
        x, y, width = panel.x + pad, panel.y + pad, panel.w - 2 * pad
        half = (width - gap) / 2

        if app.session.mode is Mode.FREE:
            rows = [
                [(tr.SCRAMBLE, Act.SCRAMBLE, app.scramble), (tr.RESET, Act.RESET, app.reset)],
                [(tr.UNDO, Act.UNDO, app.undo), (tr.REDO, Act.REDO, app.redo)],
                [(tr.HINT, Act.HINT, app.request_hint), (tr.SOLVE, Act.SOLVE, app.request_solve)],
            ]
            for buttons in rows:
                for i, (name, act, run) in enumerate(buttons):
                    rect = Rect(x + i * (half + gap), y, half, row)
                    if ui.button(name, rect, name, disabled_reason=self._reason(act)):
                        run()
                y += row + gap
        else:
            if ui.button(tr.NEW_GAME, Rect(x, y, width, row), tr.NEW_GAME, Style.PRIMARY):
                self.ask_new_game()
            y += row + gap
        if ui.button(tr.RESET_VIEW, Rect(x, y, width, row), tr.RESET_VIEW):
            app.camera.reset()
        y += row + gap

        count = app.session.history.turn_count
        ui.label(x, y, tr.TURN_COUNT.format(count=count), bold=True)
        y += ui.px(30)

        scramble = app.session.scramble_text
        ui.label(x, y, tr.SCRAMBLE_TEXT, theme.SMALL, theme.MUTED)
        if scramble:
            rect = Rect(x + width - ui.px(60), y - ui.px(3), ui.px(60), ui.px(24))
            if ui.button("copy", rect, tr.COPY):
                glfw.set_clipboard_string(None, scramble)
                app.notify(tr.COPIED)
        y += ui.px(24)
        text, color = (scramble, theme.TEXT) if scramble else (tr.NO_SCRAMBLE, theme.FAINT)
        y += ui.paragraph(x, y, width, text, theme.SMALL, color) + gap

        self._move_list(Rect(x, y, width, panel.y + panel.h - pad - y))

    def _move_list(self, area: Rect) -> None:
        """History, or the solution while the app is solving."""
        ui, session = self.ui, self.app.session
        if session.state is State.AUTO_SOLVING:
            moves, current = session.solution, session.solution_index
            title = tr.SOLUTION.format(index=current, total=len(moves))
        else:
            done, undone = session.history.done, session.history.undone
            moves, current = done + undone[::-1], len(done)
            title = tr.HISTORY
        ui.label(area.x, area.y, title, theme.SMALL, theme.MUTED)
        top = ui.px(24)
        area = Rect(area.x, area.y + top, area.w, area.h - top)
        if area.h < ui.px(20):
            return
        if not moves:
            ui.label(area.x, area.y, tr.NO_HISTORY, theme.SMALL, theme.FAINT)
            return
        line = ui.px(26)
        content = ceil(len(moves) / MOVES_PER_ROW) * line
        if self._moves_seen != (current, len(moves)):
            # Follow the current move, but let the player scroll freely in between.
            self._moves_seen = (current, len(moves))
            self._moves_scroll = max(0, current - 1) // MOVES_PER_ROW * line - area.h + 2 * line
        self._moves_scroll = ui.scroll(area, self._moves_scroll, content)
        ui.draw.set_clip(area)
        cell = (area.w - ui.px(8)) / MOVES_PER_ROW
        first = int(self._moves_scroll // line)
        for r in range(first, first + int(area.h // line) + 2):
            for i in range(r * MOVES_PER_ROW, min((r + 1) * MOVES_PER_ROW, len(moves))):
                box = Rect(
                    area.x + (i % MOVES_PER_ROW) * cell,
                    area.y + r * line - self._moves_scroll,
                    cell,
                    line,
                )
                color = theme.TEXT if i < current else theme.FAINT
                if session.state is State.AUTO_SOLVING and i == current:
                    ui.draw.rect(box.inset(ui.px(2)), theme.ACCENT, ui.px(5))
                    color = theme.WHITE
                ui.draw.text_centered(box.center, str(moves[i]), ui.font(theme.NORMAL), color)
        ui.draw.set_clip(None)

    def _face_labels(self, viewport: Viewport) -> None:
        ui, camera = self.ui, self.app.camera
        for face, normal in NORMALS.items():
            point = np.array(normal) * 1.5
            if np.dot(normal, camera.eye - point) <= 0:
                continue
            x, y = project(camera, viewport, point)
            badge = ui.px(28)
            ui.draw.rect(Rect(x - badge / 2, y - badge / 2, badge, badge), theme.SHADOW, badge / 2)
            ui.draw.text_centered((x, y), face, ui.font(theme.NORMAL), theme.WHITE, bold=True)

    def _timer(self, viewport: Viewport) -> None:
        ui, session = self.ui, self.app.session
        center = viewport.x + viewport.free_width / 2
        top = ui.px(theme.BAR_HEIGHT)
        color, caption = theme.TEXT, ""
        text = tr.format_time(int(session.elapsed * 1000))
        if session.state is State.INSPECTION:
            if session.inspection_limit:
                left = session.inspection_left
                text = str(ceil(left))
                color = theme.ALERT if left <= 5 else theme.WARNING
                caption = tr.INSPECTING
            else:
                caption = tr.INSPECTING_FREE
        elif session.state is State.SOLVED:
            caption = tr.PRESS_NEW_GAME
            if session.result is not None:
                color = theme.GOOD
        font = ui.font(theme.TIMER)
        # Fixed width while running, so the digits do not shake.
        shape = "".join("0" if c.isdigit() else c for c in text)
        x = center - text_width(shape, font, True) / 2
        for char, slot in zip(text, shape, strict=True):
            width = text_width(slot, font, True)
            ui.draw.text_centered((x + width / 2, top + ui.px(46)), char, font, color, bold=True)
            x += width
        if caption:
            ui.draw.text_centered(
                (center, top + ui.px(90)), caption, ui.font(theme.SMALL), theme.MUTED
            )

    def _card(self, viewport: Viewport, width: float) -> Rect:
        ui = self.ui
        height = ui.px(58)
        width = min(ui.px(width), viewport.free_width - ui.px(16))
        rect = Rect(
            viewport.x + (viewport.free_width - width) / 2,
            ui.height - height - ui.px(13),
            width,
            height,
        )
        ui.region(rect)
        ui.panel(rect, theme.CARD, 10, outline=True)
        return rect

    def _status(self, viewport: Viewport) -> None:
        """One card under the cube: search, automatic solving, hint or a message."""
        ui, app = self.ui, self.app
        pad, gap, row = ui.px(theme.PADDING), ui.px(theme.GAP), ui.px(theme.ROW)
        font = theme.NORMAL
        if app.session.state is State.AUTO_SOLVING:
            card = self._card(viewport, 520)
            y = card.y + (card.h - row) / 2
            paused = app.session.paused
            x = card.x + card.w - pad
            buttons = [
                (tr.STOP, Style.DANGER, "", app.stop_auto),
                (tr.STEP, Style.NORMAL, "" if paused else tr.STEP_NEEDS_PAUSE, app.step_auto),
                (
                    tr.RESUME if paused else tr.PAUSE,
                    Style.PRIMARY,
                    "",
                    lambda: app.set_paused(not paused),
                ),
            ]
            for name, style, reason, run in buttons:
                x -= ui.px(104)
                if ui.button(f"auto{name}", Rect(x, y, ui.px(104), row), name, style, reason):
                    run()
                x -= gap
            if x - card.x > ui.px(120):
                state = tr.AUTO_PAUSED if paused else tr.AUTO_RUNNING
                ui.label(card.x + pad, y + ui.px(7), state, font)
        elif app.purpose is not None:
            card = self._card(viewport, 320)
            y = card.y + (card.h - row) / 2
            ui.label(card.x + pad, y + ui.px(7), tr.SOLVING, font)
            rect = Rect(card.x + card.w - pad - ui.px(80), y, ui.px(80), row)
            if ui.button("cancel", rect, tr.CANCEL):
                app.cancel_solver()
        elif app.hint is not None:
            card = self._card(viewport, 430)
            box = Rect(card.x + pad, card.y + (card.h - row) / 2, ui.px(48), row)
            ui.draw.rect(box, theme.ACCENT, ui.px(theme.RADIUS))
            ui.draw.text_centered(box.center, str(app.hint), ui.font(18), theme.WHITE, bold=True)
            ui.label(box.x + box.w + pad, box.y + ui.px(7), tr.hint_text(app.hint), font)
        elif app.message_visible:
            width = text_width(app.message, ui.font(font)) / ui.scale + 2 * theme.PADDING
            card = self._card(viewport, width + 2)
            ui.draw.text_centered(card.center, app.message, ui.font(font), theme.TEXT)

    # Popups

    def _dim(self) -> None:
        whole = Rect(0, 0, self.ui.width, self.ui.height)
        self.ui.region(whole)
        self.ui.draw.rect(whole, theme.DIM)

    def _window(self, title: str, width: float, height: float) -> Rect:
        """Centered card with a title and a close button; returns the content area."""
        ui = self.ui
        w = min(ui.px(width), ui.width - ui.px(16))
        h = min(ui.px(height), ui.height - ui.px(16))
        card = Rect(round((ui.width - w) / 2), round((ui.height - h) / 2), w, h)
        ui.panel(card, theme.CARD, 12, outline=True)
        pad = ui.px(20)
        ui.label(card.x + pad, card.y + ui.px(14), title, theme.TITLE, bold=True)
        size = ui.px(32)
        close = Rect(card.x + card.w - size - ui.px(12), card.y + ui.px(12), size, size)
        if ui.button("close", close, tr.CLOSE_ICON, size=26):
            self.close_top()
        top = ui.px(58)
        return Rect(card.x + pad, card.y + top, card.w - 2 * pad, card.h - top - pad)

    def _result(self) -> None:
        ui, result = self.ui, self.app.session.result
        if result is None:
            self.popup = None
            return
        area = self._window(tr.RESULT, 380, 330)
        time_text = tr.format_time(result.time_ms)
        middle = area.x + area.w / 2
        record = self.app.new_record
        color = theme.GOOD if record else theme.TEXT
        ui.draw.text_centered((middle, area.y + ui.px(34)), time_text, ui.font(52), color, True)
        if record:
            y = area.y + ui.px(80)
            ui.draw.text_centered((middle, y), tr.NEW_RECORD, ui.font(18), theme.GOOD, True)
        y = area.y + ui.px(108)
        for name, value in ((tr.TURNS, str(result.turns)), (tr.TPS, f"{result.tps:.2f}")):
            self._pair(area, y, name, value)
            y += ui.px(32)
        row, gap = ui.px(theme.ROW), ui.px(theme.GAP)
        half = (area.w - gap) / 2
        y = area.y + area.h - row
        if ui.button("result-new", Rect(area.x, y, half, row), tr.NEW_GAME, Style.PRIMARY):
            self.ask_new_game()
        if ui.button("result-close", Rect(area.x + half + gap, y, half, row), tr.CLOSE):
            self.popup = None

    def _pair(self, area: Rect, y: float, name: str, value: str) -> None:
        ui = self.ui
        ui.label(area.x, y, name, color=theme.MUTED)
        width = text_width(value, ui.font(theme.NORMAL), True)
        ui.label(area.x + area.w - width, y, value, bold=True)

    def _settings(self) -> None:
        ui, settings = self.ui, self.app.settings
        area = self._window(tr.SETTINGS, 520, 380)
        line = ui.px(48)
        control = ui.px(200)
        x = area.x + area.w - control
        row = ui.px(theme.ROW)
        rows = [Rect(area.x, area.y + i * line, area.w, row) for i in range(6)]
        names = [
            tr.TURN_SPEED,
            tr.SENSITIVITY,
            tr.PALETTE,
            tr.FONT_SIZE,
            tr.FACE_LABELS,
            tr.INSPECTION,
        ]
        for rect, name in zip(rows, names, strict=True):
            ui.label(rect.x, rect.y + ui.px(7), name)

        def value_label(rect: Rect, text: str) -> None:
            width = text_width(text, ui.font(theme.SMALL))
            ui.label(x - width - ui.px(14), rect.y + ui.px(9), text, theme.SMALL, theme.MUTED)

        def control_rect(rect: Rect) -> Rect:
            return Rect(x, rect.y, control, row)

        value_label(rows[0], tr.MILLISECONDS.format(value=settings.turn_ms))
        settings.turn_ms = int(
            ui.slider("speed", control_rect(rows[0]), settings.turn_ms, 50, 400, 10)
        )
        value_label(rows[1], f"{settings.mouse_sensitivity:.1f}×")
        settings.mouse_sensitivity = round(
            ui.slider("mouse", control_rect(rows[1]), settings.mouse_sensitivity, 0.3, 3.0, 0.1), 1
        )
        palettes = ["standard", "colorblind"]
        chosen = ui.segments(
            "palette",
            control_rect(rows[2]),
            [tr.PALETTE_STANDARD, tr.PALETTE_COLORBLIND],
            palettes.index(settings.palette),
        )
        settings.palette = palettes[chosen]
        rect = control_rect(rows[3])
        step = 0
        if ui.button("font-", Rect(rect.x, rect.y, row, row), tr.MINUS):
            step = -1
        if ui.button("font+", Rect(rect.x + rect.w - row, rect.y, row, row), tr.PLUS):
            step = 1
        ui.draw.text_centered(
            rect.center, str(settings.font_size), ui.font(theme.NORMAL), theme.TEXT, True
        )
        settings.font_size = min(max(settings.font_size + step, 14), 22)
        settings.face_labels = ui.checkbox("labels", rows[4], settings.face_labels)
        settings.inspection = ui.checkbox("inspection", rows[5], settings.inspection)

    def _stats(self) -> None:
        ui, stats = self.ui, self.app.stats
        area = self._window(tr.STATS, 540, 540)
        self._pair(area, area.y, tr.BEST, tr.format_time(stats.best_ms))
        self._pair(area, area.y + ui.px(28), tr.AVERAGE_5, tr.format_time(stats.average_of_5_ms))
        y = area.y + ui.px(66)
        row = ui.px(theme.ROW)
        bottom = area.y + area.h - row - ui.px(12)
        if not stats.solves:
            ui.label(area.x, y, tr.NO_GAMES, color=theme.FAINT)
        else:
            columns = [area.x, area.x + ui.px(40), area.x + ui.px(230), area.x + ui.px(350)]
            headers = ["#", tr.DATE, tr.TIME, tr.TURNS]
            ui.label(area.x, y, tr.RECENT, bold=True)
            y += ui.px(28)
            for x, header in zip(columns, headers, strict=True):
                ui.label(x, y, header, theme.SMALL, theme.MUTED)
            y += ui.px(24)
            table = Rect(area.x, y, area.w, bottom - y)
            line = ui.px(27)
            solves = stats.recent
            self._stats_scroll = ui.scroll(table, self._stats_scroll, len(solves) * line)
            ui.draw.set_clip(table)
            for i, solve in enumerate(solves):
                top = table.y + i * line - self._stats_scroll
                local = datetime.fromisoformat(solve.date).astimezone()
                values = [
                    str(i + 1),
                    local.strftime("%d/%m/%Y %H:%M"),
                    tr.format_time(solve.time_ms),
                    str(solve.turns),
                ]
                best = solve.time_ms == stats.best_ms
                for x, value in zip(columns, values, strict=True):
                    ui.label(x, top, value, color=theme.GOOD if best else theme.TEXT)
            ui.draw.set_clip(None)
        rect = Rect(area.x, area.y + area.h - row, ui.px(170), row)
        reason = "" if stats.solves else tr.NO_GAMES
        if ui.button("clear", rect, tr.CLEAR_STATS, Style.DANGER, reason):
            self.confirm = Confirm.CLEAR_STATS

    def _help(self) -> None:
        ui = self.ui
        area = self._window(tr.HELP, 620, 80 + 30 * len(tr.HELP_ROWS))
        for i, (keys, meaning) in enumerate(tr.HELP_ROWS):
            y = area.y + i * ui.px(30)
            ui.label(area.x, y, keys, bold=True)
            ui.label(area.x + ui.px(190), y, meaning, color=theme.MUTED)

    def _confirm(self, confirm: Confirm) -> None:
        ui, app = self.ui, self.app
        clearing = confirm is Confirm.CLEAR_STATS
        area = self._window(tr.CONFIRM, 420, 200)
        ui.paragraph(area.x, area.y, area.w, tr.CONFIRM_CLEAR if clearing else tr.CONFIRM_LEAVE)
        row, gap = ui.px(theme.ROW), ui.px(theme.GAP)
        half = (area.w - gap) / 2
        y = area.y + area.h - row
        no = tr.CANCEL if clearing else tr.KEEP_PLAYING
        yes = tr.DELETE if clearing else tr.LEAVE
        if ui.button("confirm-no", Rect(area.x, y, half, row), no):
            self.confirm = None
        if ui.button("confirm-yes", Rect(area.x + half + gap, y, half, row), yes, Style.DANGER):
            self.confirm = None
            if clearing:
                app.clear_stats()
            elif confirm is Confirm.NEW_GAME:
                self.popup = None
                app.new_game()
            else:
                app.set_mode(Mode.FREE)
