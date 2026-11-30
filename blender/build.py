"""Copy the octim core into the extension, optionally zip it with Blender.

  python blender/build.py                 # vendor python/octim -> blender/octim_blender/octim
  python blender/build.py --zip BLENDER   # also build dist/octim-<version>.zip with that blender.exe
"""
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "blender" / "octim_blender"


def vendor():
    dst = EXT / "octim"
    shutil.rmtree(dst, ignore_errors=True)
    shutil.copytree(ROOT / "python" / "octim", dst, ignore=shutil.ignore_patterns("__pycache__"))
    return dst


if __name__ == "__main__":
    print("vendored", vendor())
    if len(sys.argv) == 3 and sys.argv[1] == "--zip":
        (ROOT / "dist").mkdir(exist_ok=True)
        subprocess.run([sys.argv[2], "--command", "extension", "build", "--source-dir", str(EXT),
                        "--output-dir", str(ROOT / "dist")], check=True)
