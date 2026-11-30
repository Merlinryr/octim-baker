"""Headless bake. Prints one line `OCTIM {json report}` and exits 1 on failure.

  blender -b scene.blend --python-exit-code 1 --python cli.py -- bake.json

bake.json: {"output": "tree.glb", "objects": ["Tree"], "grid": 8, "cell": 256, "layout": "hemi",
            "samples": 16, "alpha_cutoff": 0.5, "image_format": "png", "half": false}
Only "output" is required. Without "objects", every visible object with geometry is baked.
Paths are relative to the current directory.
"""
import json
import sys
from pathlib import Path

import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from octim_blender.bake import bake  # noqa: E402
from octim_blender.octim import inspect  # noqa: E402


def main():
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if len(args) != 1:
        raise SystemExit("usage: blender -b scene.blend --python-exit-code 1 --python cli.py -- bake.json")
    cfg = json.loads(Path(args[0]).read_text())
    output = Path(cfg.pop("output"))
    names = cfg.pop("objects", None)
    scene = bpy.context.scene
    if names is None:
        objects = [o for o in scene.objects if o.visible_get() and not o.hide_render and o.type != "CAMERA"]
    else:
        missing = [n for n in names if n not in scene.objects]
        if missing:
            raise ValueError(f"objects not in scene {scene.name!r}: {missing}")
        objects = [scene.objects[n] for n in names]
    files = bake(objects, name=cfg.pop("name", output.stem), **cfg)
    output.parent.mkdir(parents=True, exist_ok=True)
    for suffix, data in files.items():
        output.with_name(output.stem + suffix + output.suffix).write_bytes(data)
    data = files[""]
    print("OCTIM " + json.dumps({"output": str(output), "bytes": len(data)} | inspect(data)), flush=True)


try:
    main()
except Exception as e:
    print("OCTIM " + json.dumps({"ok": False, "errors": [f"{type(e).__name__}: {e}"]}), flush=True)
    raise
