"""Octim: bake octahedral impostors to one glTF (.glb) file. UI: 3D View > Sidebar > Octim."""
import os

import bpy
from bpy.props import BoolProperty, EnumProperty, FloatProperty, IntProperty, PointerProperty, StringProperty

from . import preview
from .bake import bake_steps


class OctimSettings(bpy.types.PropertyGroup):
    output: StringProperty(name="Output", subtype="FILE_PATH", default="//impostor.glb",
                           description="Where the .glb is written (// = next to the .blend)")
    grid: IntProperty(name="Views per side", default=8, min=2, max=32,
                      description="The atlas holds views per side x views per side pictures")
    cell: EnumProperty(name="View size", default="256", description="Pixels per view",
                       items=[(s, f"{s} px", "") for s in ("64", "128", "256", "512", "1024")])
    layout: EnumProperty(name="Layout", default="hemi", items=[
        ("hemi", "Upper hemisphere", "Views from above the horizon only (trees, props on the ground)"),
        ("full", "Full sphere", "Views from every direction (floating or flying objects)")])
    samples: IntProperty(name="Samples", default=16, min=1, max=4096, description="Cycles samples per view")
    alpha_cutoff: FloatProperty(name="Alpha cutoff", default=0.5, min=0.31, max=1.0)
    image_format: EnumProperty(name="Images", default="png", items=[
        ("png", "PNG", "Core glTF, works everywhere"),
        ("webp", "WebP", "Smaller, needs EXT_texture_webp support in the viewer"),
        ("ktx2", "KTX2", "Smallest, GPU-compressed (~2.7x less memory); needs the ktx tool on PATH and a KTX2 transcoder in the viewer")])
    half: BoolProperty(name="Half-res file for phones", default=False,
                       description="Also write <output>_half.glb: views at half resolution, a quarter of the memory and download")
    show_strips: BoolProperty(name="Show strips", default=False, update=preview.redraw,
                              description="Overlay the strips of the baked view nearest to you, read from Output")

    def options(self):
        return dict(grid=self.grid, cell=int(self.cell), layout=self.layout, samples=self.samples,
                    alpha_cutoff=self.alpha_cutoff, image_format=self.image_format, half=self.half)


class OCTIM_OT_bake(bpy.types.Operator):
    """Bake the selected objects into an octahedral impostor .glb"""
    bl_idname = "octim.bake"
    bl_label = "Bake Impostor"

    _steps = _timer = None

    @classmethod
    def poll(cls, context):
        return bool(context.selected_objects)

    def execute(self, context):  # blocking, for scripts
        steps = self._start(context)
        if steps is None:
            return {"CANCELLED"}
        try:
            while True:
                next(steps)
        except StopIteration as done:
            return self._finish(context, done.value)
        except Exception as e:
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}

    def invoke(self, context, event):  # modal: one view per timer tick, Esc cancels
        self._steps = self._start(context)
        if self._steps is None:
            return {"CANCELLED"}
        wm = context.window_manager
        self._timer = wm.event_timer_add(0.01, window=context.window)
        wm.progress_begin(0, 100)
        wm.modal_handler_add(self)
        return {"RUNNING_MODAL"}

    def modal(self, context, event):
        if event.type == "ESC":
            self._steps.close()
            self._end(context)
            self.report({"WARNING"}, "Impostor bake cancelled")
            return {"CANCELLED"}
        if event.type != "TIMER":
            return {"RUNNING_MODAL"}
        try:
            progress = next(self._steps)
        except StopIteration as done:
            self._end(context)
            return self._finish(context, done.value)
        except Exception as e:
            self._end(context)
            self.report({"ERROR"}, str(e))
            return {"CANCELLED"}
        context.window_manager.progress_update(int(progress * 100))
        context.workspace.status_text_set(f"Octim: baking views {int(progress * 100)}% (Esc to cancel)")
        return {"RUNNING_MODAL"}

    def _start(self, context):
        s = context.scene.octim
        try:
            steps = bake_steps(context.selected_objects, name=context.active_object.name if context.active_object
                               else "impostor", **s.options())
            next(steps)  # first view; raises early on bad input
            return steps
        except Exception as e:
            self.report({"ERROR"}, str(e))
            return None

    def _end(self, context):
        context.window_manager.event_timer_remove(self._timer)
        context.window_manager.progress_end()
        context.workspace.status_text_set(None)

    def _finish(self, context, files):
        path = bpy.path.abspath(context.scene.octim.output)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        stem, ext = os.path.splitext(path)
        for suffix, data in files.items():
            with open(stem + suffix + ext, "wb") as fh:
                fh.write(data)
        preview.redraw()
        self.report({"INFO"}, "Impostor written: " + ", ".join(f"{stem + k + ext} ({len(v) // 1024} KB)" for k, v in files.items()))
        return {"FINISHED"}


class OCTIM_PT_panel(bpy.types.Panel):
    bl_label = "Octahedral Impostor"
    bl_space_type, bl_region_type, bl_category = "VIEW_3D", "UI", "Octim"

    def draw(self, context):
        s, col = context.scene.octim, self.layout.column()
        for prop in ("grid", "cell", "layout", "samples", "alpha_cutoff", "image_format", "half", "output"):
            col.prop(s, prop)
        n, px = s.grid, int(s.cell)
        col.label(text=f"Atlas {n * px} x {n * px} px, {n * n} views", icon="INFO")
        col.operator(OCTIM_OT_bake.bl_idname, icon="RENDER_STILL")
        col.prop(s, "show_strips", icon="MOD_EXPLODE")


classes = (OctimSettings, OCTIM_OT_bake, OCTIM_PT_panel)


def register():
    for c in classes:
        bpy.utils.register_class(c)
    bpy.types.Scene.octim = PointerProperty(type=OctimSettings)
    preview.register()


def unregister():
    preview.unregister()
    del bpy.types.Scene.octim
    for c in reversed(classes):
        bpy.utils.unregister_class(c)
