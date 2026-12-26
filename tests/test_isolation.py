"""The solver process and the headless packages must not load any graphics library."""

import subprocess
import sys

CODE = """
import sys, pkgutil, importlib
sys.argv = ["rubik3d"]
import rubik3d.core, rubik3d.solver
for package in (rubik3d.core, rubik3d.solver):
    for module in pkgutil.iter_modules(package.__path__):
        importlib.import_module(f"{package.__name__}.{module.name}")
# multiprocessing spawn imports the main module again in the child
import runpy
runpy.run_module("rubik3d", run_name="__mp_main__")
print([m for m in ("glfw", "OpenGL", "imgui_bundle") if m in sys.modules])
"""


def test_no_graphics_imports():
    out = subprocess.run([sys.executable, "-c", CODE], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
