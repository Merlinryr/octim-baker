# Octim Blender extension

Bakes the selected objects into one `OCTIM_octahedral_impostor` `.glb` ([spec](../spec/README.md)). Rendering uses Cycles in a temporary scene, so your scene is not modified.

## Install

```
python blender/build.py --zip "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
```

Then in Blender: Edit > Preferences > Get Extensions > Install from Disk > `dist/octim-0.1.0.zip`.

## Use

- **UI:** 3D View > Sidebar (N) > Octim. Select objects, set options, click **Bake Impostor**. Esc cancels. **Show strips** overlays the strips of the baked view nearest to you, read from the Output file.
- **Headless (agents, CI):**

  ```
  python blender/build.py
  blender -b scene.blend --python-exit-code 1 --python blender/octim_blender/cli.py -- bake.json
  ```

  `bake.json`: `{"output": "tree.glb", "objects": ["Tree"], "grid": 8, "cell": 256, "layout": "hemi", "samples": 16}`. Only `output` is required. The last stdout line starting with `OCTIM ` is a JSON report; exit code 1 on failure.

## Notes

- Object rotation and scale are baked in. The impostor sits at the capture-sphere center.
- Albedo comes from the Diffuse Color pass. Principled metallic is set to 0 during the bake and restored.
- Tests: `python -m pytest blender/tests` (needs Blender; set `OCTIM_BLENDER` to blender.exe).
