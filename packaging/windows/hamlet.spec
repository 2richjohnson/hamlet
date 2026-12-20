# PyInstaller spec: HAMLET.exe (no console window) in a one-folder bundle.
# Build:  pyinstaller packaging/windows/hamlet.spec   (from the repo root, after `pip install -e .[build]`)
from PyInstaller.utils.hooks import collect_data_files, collect_submodules

hidden = collect_submodules("hamlet") + collect_submodules("uvicorn") + collect_submodules("websockets")
datas = collect_data_files("hamlet")  # web console, profiles, starter config
datas += collect_data_files("sounddevice", include_py_files=False) + collect_data_files("_sounddevice_data")

a = Analysis(["hamlet_main.py"], pathex=[], datas=datas, hiddenimports=hidden, excludes=["tkinter", "pytest"])
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="HAMLET", console=False,
          icon="hamlet.ico", version="version_info.txt")
coll = COLLECT(exe, a.binaries, a.datas, name="HAMLET")
