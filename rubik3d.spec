# PyInstaller configuration. Build with build.ps1, from a clean virtual environment.
import re
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_dynamic_libs
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

init = Path("src/rubik3d/__init__.py").read_text(encoding="utf-8")
version = re.search(r'__version__ = "(.+)"', init).group(1)
numbers = (*map(int, version.split(".")), 0)
strings = {
    "FileDescription": "Rubik 3D",
    "FileVersion": version,
    "InternalName": "Rubik3D",
    "OriginalFilename": "Rubik3D.exe",
    "ProductName": "Rubik 3D",
    "ProductVersion": version,
}
version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=numbers, prodvers=numbers),
    kids=[
        StringFileInfo([StringTable("040904B0", [StringStruct(*s) for s in strings.items()])]),
        VarFileInfo([VarStruct("Translation", [0x0409, 1200])]),
    ],
)

analysis = Analysis(
    ["src/rubik3d/__main__.py"],
    pathex=["src"],
    # Without this the packaged app fails with "Failed to load GLFW3 shared library".
    binaries=collect_dynamic_libs("glfw"),
    datas=collect_data_files("glfw") + [("assets", "assets")],
    excludes=["tkinter", "pytest", "setuptools"],
)
exe = EXE(
    PYZ(analysis.pure),
    analysis.scripts,
    exclude_binaries=True,
    name="Rubik3D",
    icon="assets/icon.ico",
    version=version_info,
    console=False,
    upx=False,
)
COLLECT(exe, analysis.binaries, analysis.datas, name="Rubik3D", upx=False)
