"""Runs inside Blender: builds a small test tree, bakes it headlessly, checks the scene is unchanged.
Usage: blender -b --factory-startup --python-exit-code 1 --python bake_scene.py -- out.glb [grid cell]"""
import json
import sys
from pathlib import Path

import bpy
import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from octim_blender.bake import bake  # noqa: E402
from octim_blender.octim import inspect  # noqa: E402

args = sys.argv[sys.argv.index("--") + 1:]
out, grid, cell = Path(args[0]), int(args[1]) if len(args) > 1 else 4, int(args[2]) if len(args) > 2 else 64


def material(name, color, metallic=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = metallic
    return m


bpy.ops.mesh.primitive_cylinder_add(radius=0.15, depth=1.4, location=(0, 0, 0.7))
trunk = bpy.context.active_object
trunk.data.materials.append(material("bark", (0.3, 0.17, 0.08)))
bpy.ops.mesh.primitive_ico_sphere_add(radius=0.9, location=(0, 0, 1.8), subdivisions=3)
crown = bpy.context.active_object
crown.data.materials.append(material("leaves", (0.2, 0.42, 0.1), metallic=1.0))  # metal: tests the swap
crown.rotation_euler = (0.3, 0.2, 0.0)
bpy.context.view_layer.update()


def snapshot():
    s = bpy.context.scene
    return {"scenes": sorted(x.name for x in bpy.data.scenes), "objects": sorted(x.name for x in bpy.data.objects),
            "cameras": len(bpy.data.cameras), "camera": s.camera.name if s.camera else None,
            "engine": s.render.engine, "res": [s.render.resolution_x, s.render.resolution_y],
            "film": s.render.film_transparent, "fmt": s.render.image_settings.file_format,
            "filepath": s.render.filepath, "passes": [s.view_layers[0].use_pass_z, s.view_layers[0].use_pass_normal],
            "metallic": bpy.data.materials["leaves"].node_tree.nodes["Principled BSDF"].inputs["Metallic"].default_value,
            "selected": sorted(o.name for o in bpy.context.selected_objects),
            "matrix": [list(r) for r in crown.matrix_world]}


before = snapshot()
files = bake([trunk, crown], grid=grid, cell=cell, samples=8, half=True)
data = files[""]
after = snapshot()
out.write_bytes(data)
# the add-on path: register, select, run the operator (blocking execute; modal needs a window)
import octim_blender  # noqa: E402
octim_blender.register()
s = bpy.context.scene.octim
s.grid, s.cell, s.samples, s.output = 2, "64", 4, str(out.with_name("operator.glb"))
s.image_format = "webp"  # Blender has no Pillow: exercises the OpenImageIO encoder
for o in bpy.context.scene.objects:
    o.select_set(o in (trunk, crown))
op = bpy.ops.octim.bake()
op_report = inspect(out.with_name("operator.glb").read_bytes()) if "FINISHED" in op else {"ok": False}
# overlay geometry: the view straight above, strips inside the card
from octim_blender.preview import load, strip_quads  # noqa: E402
imp = load(s.output)
cell, quads, card = strip_quads(imp, np.array([0.0, 1.0, 0.0]))
reach = max(np.linalg.norm(np.array(c) - imp["center"]) for q in quads for c in q)
overlay = {"cell": cell, "quads": len(quads), "inside": bool(reach <= imp["radius"] * 2 ** 0.5 + 1e-6)}
# bad input: a non-mesh selection reports an error, an empty selection disables the button
empty = bpy.data.objects.new("octim_test_empty", None)
bpy.context.scene.collection.objects.link(empty)
for o in bpy.context.scene.objects:
    o.select_set(o is empty)
errors = {}
try:
    errors["non_mesh"] = sorted(bpy.ops.octim.bake())
except RuntimeError as e:  # background mode raises ERROR reports
    errors["non_mesh"] = str(e)
empty.select_set(False)
errors["empty_poll"] = bpy.ops.octim.bake.poll()
bpy.data.objects.remove(empty)
octim_blender.unregister()
half = inspect(files["_half"])
report = inspect(data) | {"half_ok": half["ok"], "half_size": half["images"]["albedo"]["size"], "scene_unchanged": before == after, "operator": sorted(op), "operator_ok": op_report["ok"], "overlay": overlay, "errors": errors,
                          "diff": {k: (before[k], after[k]) for k in before if before[k] != after[k]}}
print("OCTIM " + json.dumps(report), flush=True)
