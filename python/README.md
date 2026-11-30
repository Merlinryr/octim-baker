# octim (Python core)

Bakes `OCTIM_octahedral_impostor` GLB files ([spec](../spec/README.md)) from rendered views. Needs numpy; WebP needs Pillow or OpenImageIO (Blender bundles OpenImageIO).

Run from this folder, or `pip install -e .` once:

```
python -m octim --help
python -m octim views --radius 1.9 --center 0 1.4 0 --grid 8        # bake cameras as JSON
python -m octim encode passes.npz --config bake.json -o tree.glb    # passes -> GLB
python -m octim inspect tree.glb                                    # check against the spec
python -m pytest
```

From Python (what the addons do):

```python
from octim import Baker, bounding_sphere
center, radius = bounding_sphere(vertices)          # glTF axes, y up
b = Baker(radius=radius, center=center, grid=8, cell=256)
for v in b.views():                                 # render each camera orthographically
    b.add_view(v["i"], v["j"], color, alpha, normal, distance)
open("tree.glb", "wb").write(b.glb())               # or b.glb("webp"), b.glb("ktx2") (needs `ktx` on PATH)
open("tree_half.glb", "wb").write(b.glb(half=True))  # half-res views for phones (CLI: encode --half)
```
