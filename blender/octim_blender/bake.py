"""Render the octim views of some objects with Cycles and encode the impostor GLB.

The bake runs in a temporary scene that links the objects, so the user's scene, camera and render
settings are never touched. Only Principled BSDF metallic values are changed during the bake (metals
have a black Diffuse Color pass) and they are restored afterwards.
"""
import os
import shutil
import tempfile

import bpy
import numpy as np
import OpenImageIO as oiio
from mathutils import Matrix, Vector

from .octim import Baker, bounding_sphere


def to_blender(v):  # glTF (y up) -> Blender (z up)
    return Vector((v[0], -v[2], v[1]))


def world_points(objects):
    """Evaluated world-space vertices of every object, in glTF axes."""
    deps = bpy.context.evaluated_depsgraph_get()
    pts = []
    for obj in objects:
        ev = obj.evaluated_get(deps)
        mesh = ev.to_mesh()
        try:
            co = np.empty(len(mesh.vertices) * 3, np.float32)
            mesh.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3) @ np.array(ev.matrix_world)[:3, :3].T + np.array(ev.matrix_world)[:3, 3]
            pts.append(co)
        finally:
            ev.to_mesh_clear()
    p = np.concatenate(pts) if pts else np.zeros((0, 3))
    if not len(p):
        raise ValueError("the objects have no geometry to bake")
    return np.stack([p[:, 0], p[:, 2], -p[:, 1]], 1)


def read_passes(path):
    """Multilayer EXR -> {"Combined.A": array, "Depth.Z": ...}. Blender 5 writes one part per pass."""
    inp = oiio.ImageInput.open(path)
    if inp is None:
        raise RuntimeError(f"cannot read render {path}: {oiio.geterror()}")
    out, k = {}, 0
    try:
        while inp.seek_subimage(k, 0):
            spec = inp.spec()
            px = inp.read_image(k, 0, 0, spec.nchannels, oiio.FLOAT).reshape(spec.height, spec.width, spec.nchannels)
            for c, name in enumerate(spec.channelnames):
                out[name.split(".", 1)[1]] = px[..., c]
            k += 1
    finally:
        inp.close()
    return out


def metallic_inputs(objects):
    seen, out = set(), []
    for obj in objects:
        for slot in obj.material_slots:
            mat = slot.material
            if mat and mat.use_nodes and mat.name not in seen:
                seen.add(mat.name)
                out += [n.inputs["Metallic"] for n in mat.node_tree.nodes
                        if n.type == "BSDF_PRINCIPLED" and not n.inputs["Metallic"].is_linked]
    return out


def bake_steps(objects, *, grid=8, cell=256, layout="hemi", samples=16, alpha_cutoff=0.5,
               image_format="png", name="impostor", half=False):
    """Generator: yields progress in [0, 1) after each view, returns Baker.glbs (StopIteration.value):
    {file-name suffix: GLB bytes}, "_half" only with half.
    Closing it early (cancel) still cleans up."""
    objects = [o for o in objects if o.type in {"MESH", "CURVE", "SURFACE", "META", "FONT", "CURVES"}]
    if not objects:
        raise ValueError("select at least one object with geometry")
    if image_format == "ktx2" and not shutil.which("ktx"):  # fail before the render, not after
        raise ValueError("KTX2 needs the ktx tool (KTX-Software 4.3+) on PATH")
    center, radius = bounding_sphere(world_points(objects))
    baker = Baker(radius=radius, center=center, grid=grid, cell=cell, layout=layout, alpha_cutoff=alpha_cutoff)
    scene = bpy.data.scenes.new("octim_bake")
    cam = bpy.data.objects.new("octim_bake_camera", bpy.data.cameras.new("octim_bake_camera"))
    metal = [(i, i.default_value) for i in metallic_inputs(objects)]
    tmpdir = tempfile.mkdtemp(prefix="octim_")
    try:
        for o in objects:
            scene.collection.objects.link(o)
        scene.collection.objects.link(cam)
        scene.camera = cam
        cam.data.type = "ORTHO"
        cam.data.ortho_scale = 2 * radius
        cam.data.clip_start, cam.data.clip_end = 0.5 * radius, 3.5 * radius
        r = scene.render
        r.engine = "CYCLES"
        scene.cycles.samples = samples
        scene.cycles.use_denoising = False
        r.use_compositing = r.use_sequencer = False
        r.film_transparent = True
        r.resolution_x = r.resolution_y = cell
        r.resolution_percentage = 100
        fmt = r.image_settings
        if hasattr(fmt, "media_type"):  # Blender 5+
            fmt.media_type = "MULTI_LAYER_IMAGE"
        fmt.file_format = "OPEN_EXR_MULTILAYER"
        fmt.color_depth = "32"
        layer = scene.view_layers[0]
        layer.use_pass_diffuse_color = layer.use_pass_normal = layer.use_pass_z = True
        for inp, _ in metal:
            inp.default_value = 0.0
        views = baker.views()
        for k, v in enumerate(views):
            f, rt, up = to_blender(v["direction"]), to_blender(v["right"]), to_blender(v["up"])
            m = Matrix((rt, up, f)).transposed().to_4x4()  # camera looks down its -Z (= -f)
            m.translation = to_blender(v["position"])
            cam.matrix_world = m
            r.filepath = os.path.join(tmpdir, f"view_{k}.exr")
            bpy.ops.render.render(write_still=True, scene=scene.name)
            p = read_passes(r.filepath)
            os.remove(r.filepath)
            color = np.dstack([p["Diffuse Color.R"], p["Diffuse Color.G"], p["Diffuse Color.B"]])
            normal = np.dstack([p["Normal.X"], p["Normal.Z"], -p["Normal.Y"]])  # Blender world -> glTF
            baker.add_view(v["i"], v["j"], color, p["Combined.A"], normal, p["Depth.Z"], premultiplied=True)
            yield (k + 1) / (len(views) + 1)
        return baker.glbs(image_format, name, half)
    finally:
        for inp, value in metal:
            inp.default_value = value
        cam_data = cam.data
        bpy.data.objects.remove(cam)
        bpy.data.cameras.remove(cam_data)
        bpy.data.scenes.remove(scene)
        try:
            os.rmdir(tmpdir)
        except OSError:
            pass


def bake(objects, **kw):
    """Blocking bake; returns {file-name suffix: GLB bytes} like bake_steps."""
    steps = bake_steps(objects, **kw)
    try:
        while True:
            next(steps)
    except StopIteration as done:
        return done.value
