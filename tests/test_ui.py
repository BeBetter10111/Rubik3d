import pytest

from rubik3d.core.moves import Move
from rubik3d.core.session import Blocked
from rubik3d.ui import strings as tr
from rubik3d.ui.draw import Rect, load_font, text_width, wrap_text
from rubik3d.ui.toolkit import Ui

BUTTON = Rect(100, 100, 80, 30)
INSIDE, OUTSIDE = (120, 110), (10, 10)


def frame(ui, mouse, widget):
    ui.begin(800, 600, 1.0, mouse)
    ui.region(BUTTON)
    result = widget(ui)
    ui.end()
    return result


def test_button_click_needs_press_and_release_inside():
    ui = Ui()

    def button(u, **kwargs):
        return u.button("b", BUTTON, "OK", **kwargs)

    ui.press()
    assert not frame(ui, INSIDE, button)
    ui.release()
    assert frame(ui, INSIDE, button)
    assert not frame(ui, INSIDE, button)

    ui.press()
    ui.release()
    assert frame(ui, INSIDE, button)  # fast click within one frame

    ui.press()
    frame(ui, OUTSIDE, button)
    ui.release()
    assert not frame(ui, INSIDE, button)

    ui.press()
    frame(ui, INSIDE, button)
    ui.cancel()
    ui.release()
    assert not frame(ui, INSIDE, button)

    ui.press()
    ui.release()
    assert not frame(ui, INSIDE, lambda u: button(u, disabled_reason="no"))


def test_widgets_under_a_popup_do_nothing():
    ui = Ui()

    def covered(u):
        u.interactive = False
        return u.button("b", BUTTON, "OK")

    ui.press()
    ui.release()
    assert not frame(ui, INSIDE, covered)


def test_mouse_capture_uses_last_frame():
    ui = Ui()
    assert not ui.captures(*INSIDE)
    frame(ui, OUTSIDE, lambda u: None)
    assert ui.captures(*INSIDE)
    assert not ui.captures(*OUTSIDE)


def test_slider_and_checkbox():
    ui = Ui()

    def slider(u):
        return u.slider("s", BUTTON, 50, 0, 100, 10)

    ui.press()
    frame(ui, INSIDE, slider)
    assert frame(ui, (500, 110), slider) == 100  # keeps following outside its area
    assert frame(ui, (0, 110), slider) == 0
    ui.release()
    frame(ui, INSIDE, slider)
    assert frame(ui, (500, 110), slider) == 50
    ui.press()
    ui.release()
    assert frame(ui, INSIDE, lambda u: u.checkbox("c", BUTTON, False))


def test_wrap_text():
    lines = wrap_text("R U R' U' " * 10, 100, 14)
    assert " ".join(lines) == ("R U R' U' " * 10).strip()
    assert all(text_width(line, 14) <= 100 for line in lines)


def all_strings():
    for name, value in vars(tr).items():
        if name.startswith("_") or not name.isupper():
            continue
        if isinstance(value, str):
            yield value
        elif isinstance(value, dict):
            yield from (v for v in value.values() if isinstance(v, str))
        elif isinstance(value, list):
            yield from (text for row in value for text in row)


@pytest.mark.parametrize("bold", [False, True])
def test_font_has_every_character(bold):
    font = load_font(32, bold)
    missing = bytes(font.getmask("\uffff"))
    chars = {c for text in all_strings() for c in text if not c.isspace()}
    assert len(chars) > 80
    assert [c for c in sorted(chars) if bytes(font.getmask(c)) == missing] == []


def test_texts():
    assert set(tr.BLOCKED) == set(Blocked)
    assert tr.format_time(None) == "–"
    assert tr.format_time(9_059) == "9.05"
    assert tr.format_time(61_540) == "1:01.54"
    assert tr.hint_text(Move("R", -1)) == "Xoay mặt phải ngược chiều kim đồng hồ"
