# PyInstaller spec for the engine sidecar (onedir). Build: scripts/build_engine.sh
import sys
from PyInstaller.utils.hooks import collect_all, collect_data_files

datas, binaries, hiddenimports = [], [], ["tiktoken_ext.openai_public", "tiktoken_ext"]
packages = ["imageio_ffmpeg", "certifi"]
if sys.platform == "darwin":
    packages += ["mlx", "mlx_whisper"]          # Apple Silicon speech-to-text (Metal)
else:
    packages += ["faster_whisper", "ctranslate2"]
for pkg in packages:
    d, b, h = collect_all(pkg)
    datas += d; binaries += b; hiddenimports += h
for pkg in ["docx", "pptx"]:                       # their default templates
    datas += collect_data_files(pkg)
datas += [("../engine/skills/builtin", "engine/skills/builtin")]  # the built-in SKILL.md files

a = Analysis(
    ["engine_main.py"],
    pathex=[".."],
    datas=datas, binaries=binaries, hiddenimports=hiddenimports,
    # torch is pulled in by mlx-whisper's install requirements but never imported at runtime: keep it out (−566 MB)
    excludes=["torch", "torchvision", "torchaudio", "sympy", "tkinter", "matplotlib", "IPython", "pytest", "PyInstaller",
              # only used by mlx-whisper's word timestamps (stubbed in engine_main.py) and the optional HF accelerator
              "numba", "llvmlite", "scipy", "hf_xet"],
    noarchive=False,
    optimize=2,  # ship .pyc without docstrings or asserts (-OO): smaller, a little less to read if decompiled
)
pyz = PYZ(a.pure)
exe = EXE(pyz, a.scripts, [], exclude_binaries=True, name="meeting-copilot-engine", console=True,
          upx=False, codesign_identity=None)
coll = COLLECT(exe, a.binaries, a.datas, upx=False, name="engine")
