# Octim Baker

Bake any 3D object into a single **octahedral impostor** `.glb`, then draw thousands of them in the browser for the cost of a few triangles each.

![2,500 gnome impostors at ~240 fps in the WebGPU demo](showcase.png)

*2,500 gnomes in the web demo, WebGPU, ~240 fps. Each gnome is a 16×16 hemisphere impostor, not a mesh.*

## What is an octahedral impostor?

A detailed mesh far from the camera wastes triangles. An **impostor** replaces it with a flat card that shows a picture of the object. A single picture only looks right from one angle, so an octahedral impostor stores **many pictures taken from all around the object** and picks the ones that match the current view.

1. **Bake.** Cameras are placed on a sphere around the object, on an *octahedral* grid: the sphere is folded onto an octahedron and then flattened into a square, so the views pack into one N×N texture atlas with no gaps. For each view the baker saves colour + alpha and normal + depth.
2. **Render.** The card always faces the camera. The shader finds the 3 baked views closest to the current direction and blends them, so turning around the object looks smooth instead of popping. A small **depth parallax** step uses the baked depth to line the 3 views up better.
3. **Silhouette strips.** Most of a square card is empty. Each view also stores 8 horizontal strips that hug the object's outline, so the GPU only shades pixels near the object (about a third of the card for the gnome above).

With `hemi` layout the views cover only the upper half of the sphere (for objects seen from above, like trees or props on the ground). `full` covers every direction.

## What's in the repo

| Part | What it does |
|---|---|
| [`spec/`](spec/README.md) | `OCTIM_octahedral_impostor` v1: the glTF extension that stores the whole impostor in one `.glb`. Plain glTF viewers still show a flat front-view card. |
| [`blender/`](blender/README.md) | Blender extension: select objects, click **Bake Impostor**. |
| [`python/`](python/README.md) | `octim` Python core and CLI. Turns rendered views into a `.glb` and checks files against the spec. |
| [`web/`](web/README.md) | `octim-web`: zero-dependency decoder and WebGPU / WebGL2 renderer, a three.js `GLTFLoader` plugin (`octim-web/three`), and the demo shown above. |

## Install

You need **Blender 5.2**, **Python 3** with numpy, and **Node.js** for the web part.

```powershell
git clone git@github.com:Merlinryr/octim-baker.git
cd octim-baker
python blender/build.py --zip "C:/Program Files/Blender Foundation/Blender 5.2/blender.exe"
```

In Blender: *Edit > Preferences > Get Extensions > Install from Disk* and pick `dist/octim-0.1.0.zip`.

For the web demo:

```powershell
cd web
npm install
```

## Use

### 1. Bake in Blender

Open *3D View > Sidebar (N) > Octim*, select your objects and set:

| Setting | Meaning | Good start |
|---|---|---|
| Views per side | N, the atlas holds N×N views. More views = smoother turning, bigger file. | 16 |
| View size | Pixels per view. Match how big the object gets on screen. | 256 (512 for close-ups) |
| Layout | `Hemisphere` if the camera never goes below the object, else `Full sphere`. | Hemisphere |
| Samples | Cycles samples per view. | 16 |
| Alpha cutoff | Coverage threshold for the outline. | 0.5 |
| Images | PNG works everywhere. WebP is smaller but needs `EXT_texture_webp`. KTX2 is smallest and GPU-compressed (~2.7x less memory); needs the `ktx` tool (KTX-Software) to bake and the three.js adapter with a `KTX2Loader` to view. | PNG |
| Half-res file for phones | Also writes `<output>_half.glb`: views at half resolution, a quarter of the memory and download (KTX2 gnome: 3.3 MB → 1.1 MB). Your app loads it on low-memory devices, e.g. when `navigator.deviceMemory <= 4`. Softer up close; meant for small or distant impostors. | off |

Click **Bake Impostor** (Esc cancels). The panel shows the atlas size. Keep it at 4096² or less so all GPUs can load it (16 × 256 or 8 × 512). **Show strips** draws the silhouette strips of the nearest view in the viewport.

Too few views gives ghosting and soft outlines in close-ups. An 8×8 full-sphere gnome showed both. The showcase above uses 16×16 hemisphere.

Headless (CI, scripts): see [blender/README.md](blender/README.md#use).

### 2. View it in the browser

```powershell
cd web
npm run dev
```

Open http://localhost:5180. It loads the 12×12 KTX2 gnome (`web/demo/octim_gnome.glb`, or `octim_gnome_half.glb` with `?half` or on devices with ≤ 4 GB memory) through the three.js adapter; drop your own `.glb` on **Choose file**. Toggle blending, strips and parallax, raise the instance count, or tick **baked POVs** to see the baked view directions with the 3 blended views and the camera ray. URL options: `?api=webgl2|three|three-webgl`, `?compare=webgpu,three` (side by side), `?src=file.glb`, `?half`, `?cam=yaw,pitch,dist`.

### 3. Use it in your own app

With three.js (`WebGPURenderer`, WebGPU or its WebGL2 fallback):

```ts
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { instanceData } from "octim-web";
import { OctimLoaderPlugin, setInstances } from "octim-web/three";

const gltf = await new GLTFLoader().register((p) => new OctimLoaderPlugin(p)).loadAsync("gnome.glb");
setInstances(gltf.scene.getObjectByProperty("type", "Mesh"), instanceData([[0, 0, 0], [5, 0, 0]]));
scene.add(gltf.scene);
```

Without an engine (raw WebGPU):

```ts
import { decode, decodeImages, instanceData, WebGPUImpostorRenderer } from "octim-web";

const impostor = decode(await (await fetch("gnome.glb")).arrayBuffer());
const r = await WebGPUImpostorRenderer.create(device, format, impostor, await decodeImages(impostor));
r.setInstances(instanceData([[0, 0, 0], [5, 0, 0]]));
r.draw(renderPass, { viewProj, cameraPosition });
```

WebGL2, three.js details and the full API: [web/README.md](web/README.md). Baking from your own renderer in Python: [python/README.md](python/README.md).

## Status

Early. The format spec is done. The Blender extension, Python core and web runtime work and are tested, but not finished: no per-instance rotation, KTX2 only through the three.js adapter (pages of ≤ 2048² in a texture array, so bakes above 4K load). See the [roadmap](docs/ROADMAP.md). The three.js adapter works (WebGPURenderer); a Babylon adapter and a Cinema 4D plugin are planned.

## Resources

The technique and this format build on:

- Ryan Brucks, [*Octahedral Impostors*](https://shaderbits.com/blog/octahedral-impostors) (2018), the original write-up, and his [ImpostorBaker](https://github.com/ictusbrucks/ImpostorBaker) for Unreal.
- kvy, [*Octahedral Tree Impostors*](https://kvyverse.com/octahedral-tree-impostors) (2026, CC BY 4.0): Blender bake pipeline, 8-strip silhouettes, TSL renderer.
- Popescu, [*Eight quads, not one*](https://vault80.com/blog/impostors-eight-quads/) (2026): measures the gain from silhouette strips.
- Arycama, [*Imposter Baking and Rendering*](https://arycama.github.io/2024/10/05/Imposters.html) (2024).
- Other implementations: [agargaro/octahedral-impostor](https://github.com/agargaro/octahedral-impostor) (three.js, see [*A forest of octahedral impostors*](https://discourse.threejs.org/t/a-forest-of-octahedral-impostors/85735)), [MaxRoetzler/IMP](https://github.com/MaxRoetzler/IMP) and [luezpz/URPIMP](https://github.com/luezpz/URPIMP) (Unity), [SIsilicon/Godot-Octahedral-Impostors](https://github.com/SIsilicon/Godot-Octahedral-Impostors) (Godot).

More detail in the [research note](docs/research/2026-11-30_OCTAHEDRAL_IMPOSTORS.md).
