"""Viewport overlay: the strips of the baked view nearest to the viewer, read from the output .glb."""
import os

import bpy
import gpu
import numpy as np
from gpu_extras.batch import batch_for_shader

from .bake import to_blender
from .octim.glb import EXT, read
from .octim.grid import cell_to_dir, dir_to_grid, frame_basis
from .octim.pixels import ROWS, decode_strips

FILL, EDGE, CARD = (0.1, 0.85, 1.0, 0.2), (0.1, 0.85, 1.0, 1.0), (1.0, 1.0, 1.0, 0.5)  # cyan: selection is orange
_memo = {}  # path -> (mtime, impostor); re-read when the file changes
_handle = None


def load(path):
    mtime = os.path.getmtime(path)
    if path in _memo and _memo[path][0] == mtime:
        return _memo[path][1]
    with open(path, "rb") as fh:
        gltf, bin_ = read(fh.read())
    ext = next(m["extensions"][EXT] for m in gltf["meshes"] if EXT in m.get("extensions", {}))
    acc = gltf["accessors"][ext["strips"]]
    offset = gltf["bufferViews"][acc["bufferView"]].get("byteOffset", 0) + acc.get("byteOffset", 0)
    n = ext["grid"]
    imp = dict(ext, words=np.frombuffer(bin_, "<u4", 2 * n * n, offset).reshape(-1, 2))
    _memo.clear()
    _memo[path] = (mtime, imp)
    return imp


def strip_quads(imp, direction):
    """direction: unit vector from the impostor toward the viewer, glTF axes.
    Returns (cell (i, j), strip quads, full card quad), corners in glTF axes."""
    n, R, C, layout = imp["grid"], imp["radius"], np.array(imp["center"]), imp["layout"]
    i, j = (min(n - 1, max(0, int(np.floor(g + 0.5)))) for g in dir_to_grid(direction, n, layout))
    r, u = frame_basis(cell_to_dir(i, j, n, layout))

    def quad(x0, x1, y0, y1):  # cell units 0..1, row 0 at the bottom
        return [C + R * (2 * x - 1) * r + R * (2 * y - 1) * u for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]

    left, right = imp["words"][j * n + i]
    quads = [quad(s[0], s[1], row / ROWS, (row + 1) / ROWS)
             for row, s in enumerate(decode_strips(int(left), int(right))) if s]
    return (i, j), quads, quad(0, 1, 0, 1)


def draw():
    s = bpy.context.scene.octim
    path = bpy.path.abspath(s.output)
    if not s.show_strips or not os.path.isfile(path):
        return
    try:
        imp = load(path)
    except (ValueError, KeyError, StopIteration, OSError):
        return  # not an impostor file
    view = bpy.context.region_data.view_matrix.inverted()
    toward = (view.translation - to_blender(imp["center"])) if bpy.context.region_data.is_perspective else view.col[2].xyz
    d = np.array((toward.x, toward.z, -toward.y))  # Blender -> glTF axes
    _, quads, card = strip_quads(imp, d / max(np.linalg.norm(d), 1e-9))

    def lines(qs):
        return [to_blender(q[k]) for q in qs for k in (0, 1, 1, 2, 2, 3, 3, 0)]

    flat, wide = gpu.shader.from_builtin("UNIFORM_COLOR"), gpu.shader.from_builtin("POLYLINE_UNIFORM_COLOR")
    wide.uniform_float("viewportSize", gpu.state.viewport_get()[2:])
    gpu.state.blend_set("ALPHA")
    gpu.state.depth_test_set("NONE")
    for shader, kind, coords, colour, width in (
            (wide, "LINES", lines([card]), CARD, 1.5),
            (flat, "TRIS", [to_blender(q[k]) for q in quads for k in (0, 1, 2, 0, 2, 3)], FILL, 0),
            (wide, "LINES", lines(quads), EDGE, 2.5)):
        if coords:
            if width:
                shader.uniform_float("lineWidth", width)
            shader.uniform_float("color", colour)
            batch_for_shader(shader, kind, {"pos": coords}).draw(shader)
    gpu.state.blend_set("NONE")


def redraw(_self=None, _context=None):
    for window in bpy.context.window_manager.windows:
        for area in window.screen.areas:
            if area.type == "VIEW_3D":
                area.tag_redraw()


def register():
    global _handle
    _handle = bpy.types.SpaceView3D.draw_handler_add(draw, (), "WINDOW", "POST_VIEW")


def unregister():
    bpy.types.SpaceView3D.draw_handler_remove(_handle, "WINDOW")
    _memo.clear()
