"""Headless Blender bake. Set OCTIM_BLENDER to blender.exe; skipped when Blender is not found."""
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import build  # noqa: E402

BLENDER = os.environ.get("OCTIM_BLENDER") or shutil.which("blender") or next(
    (str(p) for p in sorted(Path("C:/Program Files/Blender Foundation").glob("Blender */blender.exe"))[::-1]), None)


def run(script, *args, timeout=600):
    p = subprocess.run([BLENDER, "-b", "--factory-startup", "--python-exit-code", "1", "--python", str(script),
                        "--", *map(str, args)], capture_output=True, text=True, timeout=timeout)
    lines = [ln for ln in p.stdout.splitlines() if ln.startswith("OCTIM ")]
    assert p.returncode == 0 and lines, p.stdout[-3000:] + p.stderr[-3000:]
    return json.loads(lines[-1][6:])


@pytest.mark.skipif(not BLENDER, reason="Blender not found")
def test_headless_bake(tmp_path):
    build.vendor()
    out = tmp_path / "tree.glb"
    report = run(HERE / "bake_scene.py", out, 4, 64)
    assert report["ok"], report
    assert report["half_ok"] and list(report["half_size"]) == [128, 128], report  # 4 x 64 px -> 4 x 32
    assert report["scene_unchanged"], report["diff"]
    assert report["operator"] == ["FINISHED"] and report["operator_ok"], report
    assert 0.05 < report["strip_area"]["mean"] < 0.9
    assert report["overlay"]["quads"] > 0 and report["overlay"]["inside"], report["overlay"]
    assert "geometry" in str(report["errors"]["non_mesh"]) and report["errors"]["empty_poll"] is False, report["errors"]
    assert out.stat().st_size > 1000
