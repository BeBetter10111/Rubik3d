from math import pi

import glfw
import numpy as np
import pytest

from rubik3d.core.cube import NORMALS, SOLVED_FACELETS, Cube
from rubik3d.core.moves import Move, parse_move, parse_sequence
from rubik3d.core.session import Act, Action, Session
from rubik3d.input.drag import LayerDrag
from rubik3d.input.keyboard import Command, translate_key
from rubik3d.input.picking import mouse_ray, pick, project
from rubik3d.render.animator import Animator
from rubik3d.render.camera import Camera, Viewport
from rubik3d.render.renderer import cubie_models

VIEWPORT = Viewport(1280, 800, 0, 40, 960, 760)

# Camera (yaw, pitch) facing each face
CAMERAS = {
    "F": (20, 20),
    "R": (70, 20),
    "B": (200, 20),
    "L": (-70, 20),
    "U": (20, 70),
    "D": (20, -70),
}
# Drag along a world direction, starting on the sticker of the face that lies on
# the given cubie. Expected moves worked out by hand from the right-hand rule.
X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)
CASES = [
    ("F", (1, 0, 1), Y, 1, "R"),
    ("F", (1, 0, 1), Y, -1, "R'"),
    ("F", (0, 1, 1), X, 1, "U'"),
    ("F", (0, 1, 1), X, -1, "U"),
    ("B", (1, 0, -1), Y, 1, "R'"),
    ("B", (1, 0, -1), Y, -1, "R"),
    ("B", (0, 1, -1), X, 1, "U"),
    ("B", (0, 1, -1), X, -1, "U'"),
    ("R", (1, 0, 1), Y, 1, "F'"),
    ("R", (1, 0, 1), Y, -1, "F"),
    ("R", (1, 1, 0), Z, 1, "U"),
    ("R", (1, 1, 0), Z, -1, "U'"),
    ("L", (-1, 0, 1), Y, 1, "F"),
    ("L", (-1, 0, 1), Y, -1, "F'"),
    ("L", (-1, 1, 0), Z, 1, "U'"),
    ("L", (-1, 1, 0), Z, -1, "U"),
    ("U", (0, 1, 1), X, 1, "F"),
    ("U", (0, 1, 1), X, -1, "F'"),
    ("U", (1, 1, 0), Z, 1, "R'"),
    ("U", (1, 1, 0), Z, -1, "R"),
    ("D", (0, -1, 1), X, 1, "F'"),
    ("D", (0, -1, 1), X, -1, "F"),
    ("D", (1, -1, 0), Z, 1, "R"),
    ("D", (1, -1, 0), Z, -1, "R'"),
    # Middle layers
    ("F", (0, 0, 1), Y, 1, "M'"),
    ("F", (0, 0, 1), X, 1, "E"),
    ("U", (0, 1, 0), X, 1, "S"),
]


def start_drag(face, cubie):
    camera = Camera()
    camera.yaw, camera.pitch = CAMERAS[face]
    point = np.array(cubie) + 0.5 * np.array(NORMALS[face])
    x, y = project(camera, VIEWPORT, point)
    hit = pick(*mouse_ray(camera, VIEWPORT, x, y))
    assert hit is not None
    assert hit.cubie == cubie
    assert tuple(hit.normal) == NORMALS[face]
    return LayerDrag(hit, (x, y), camera, VIEWPORT), camera, point


def drag_by(face, cubie, vector, seconds=1.0, hold=1.0, steps=30):
    """Drag in a straight screen line; returns the drag, not yet released."""
    drag, camera, point = start_drag(face, cubie)
    start = drag.start
    along = project(camera, VIEWPORT, point + 0.1 * np.array(vector)) - start
    end = start + along * 10
    for i in range(1, steps + 1):
        drag.move(*(start + (end - start) * i / steps), i / steps * seconds)
    return drag, seconds + hold


@pytest.mark.parametrize(("face", "cubie", "axis", "sign", "expected"), CASES)
def test_drag_directions(face, cubie, axis, sign, expected):
    vector = np.array(axis) * sign * (1.5 * pi / 2 + 0.15)
    drag, now = drag_by(face, cubie, vector)
    move, remaining = drag.release(now)
    assert str(move) == expected
    assert abs(remaining.angle) < pi / 4


def test_all_faces_and_directions_are_covered():
    assert len({case[:1] + case[2:4] for case in CASES}) == 24


def test_drag_below_threshold_and_small_angle_make_no_move():
    drag, _, _ = start_drag("F", (1, 0, 1))
    drag.move(*(drag.start + [0, -7]), 0.1)
    assert drag.offset is None
    assert drag.release(0.2) == (None, None)
    drag, now = drag_by("F", (1, 0, 1), (0, 0.6, 0))
    move, remaining = drag.release(now)
    assert move is None
    assert remaining.angle == pytest.approx(drag.angle)


def test_flick_turns_a_quarter():
    drag, now = drag_by("F", (1, 0, 1), (0, 0.8, 0), seconds=0.06, hold=0.0)
    assert abs(drag.angle) < pi / 4
    assert str(drag.release(now)[0]) == "R"


def test_drag_half_turn_and_scale():
    drag, now = drag_by("F", (1, 0, 1), (0, 1.5 * pi, 0))
    assert str(drag.release(now)[0]) == "R2"
    # 1.5 world units are one radian, minus the threshold dead zone
    drag, now = drag_by("F", (1, 0, 1), (0, 1.5, 0), steps=200)
    assert abs(drag.angle) == pytest.approx(1.0, abs=0.12)


def test_release_does_not_jump():
    """The picture just before release equals the one right after applying the move."""
    for vector in [(0, 1.9, 0), (0, 3.9, 0), (0, -5.9, 0)]:
        drag, now = drag_by("F", (1, 0, 1), vector)
        cube = Cube().apply_all("U F")
        before = cubie_models(cube, drag.offset)
        move, remaining = drag.release(now)
        cube.apply(move)
        assert np.allclose(before, cubie_models(cube, remaining))


def test_pick_misses_background():
    assert pick(*mouse_ray(Camera(), VIEWPORT, 5, 45)) is None


def test_fast_keys_lose_no_move():
    session = Session()
    animator = Animator(session.execute)
    moves = parse_sequence("R U F' L D2 B M E' S x y' z R' U' F L' D B' M' E")
    assert len(moves) == 20
    for i, move in enumerate(moves):
        animator.push(Action.of(move))
        if i % 3 == 0:
            animator.update(1 / 60)
    for _ in range(600):
        animator.update(1 / 60)
    assert not animator.busy
    assert session.history.done == moves
    assert session.cube.facelets() == Cube().apply_all(moves).facelets()


def test_undo_in_queue_keeps_order():
    session = Session()
    animator = Animator(session.execute)
    animator.push(Action.of(Move("R")))
    animator.push(Action(Act.UNDO))
    animator.push(Action.of(Move("U")))
    animator.update(10)
    assert session.history.done == [Move("U")]
    assert session.cube.facelets() == Cube().apply_all("U").facelets()


def test_animation_timing():
    def seconds(moves):
        animator = Animator(Session().execute)
        for move in parse_sequence(moves):
            animator.push(Action.of(move))
        steps = 0
        while animator.busy:
            animator.update(0.001)
            steps += 1
        return steps / 1000

    assert seconds("R") == pytest.approx(0.15, abs=0.005)
    assert seconds("R2") == pytest.approx(0.225, abs=0.005)
    # Five queued: 4 and 3 left run at double speed, then 2, 1, 0 at normal speed.
    assert seconds("R U R U R") == pytest.approx(0.075 * 2 + 0.15 * 3, abs=0.01)


def test_animation_starts_at_the_old_picture():
    session = Session()
    animator = Animator(session.execute)
    before = cubie_models(session.cube, None)
    animator.push(Action.of(Move("F", 2)))
    animator.update(0.0)
    assert session.cube.facelets() != SOLVED_FACELETS
    assert np.allclose(before, cubie_models(session.cube, animator.offset))


def test_keyboard():
    press, shift, ctrl = glfw.PRESS, glfw.MOD_SHIFT, glfw.MOD_CONTROL
    for letter in "UDLRFBMESXYZ":
        base = letter.lower() if letter in "XYZ" else letter
        key = getattr(glfw, f"KEY_{letter}")
        assert translate_key(key, press, 0) == parse_move(base)
        assert translate_key(key, press, shift) == parse_move(base + "'")
        assert translate_key(key, glfw.REPEAT, 0) is None
        assert translate_key(key, glfw.RELEASE, 0) is None
    assert translate_key(glfw.KEY_Z, press, ctrl) is Command.UNDO
    assert translate_key(glfw.KEY_Y, press, ctrl) is Command.REDO
    assert translate_key(glfw.KEY_R, press, ctrl) is None
    assert translate_key(glfw.KEY_SPACE, press, 0) is Command.SPACE
