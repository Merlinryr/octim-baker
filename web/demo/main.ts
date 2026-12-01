// Viewer for OCTIM impostors. Query: ?api=webgpu|webgl2|three|three-webgl  ?compare[=api,api] (side by side, default webgpu,webgl2)  ?cam=yaw,pitch,dist  ?static  ?src=url.glb  ?half
import fullUrl from "./octim_gnome.glb?url";
import halfUrl from "./octim_gnome_half.glb?url";
import {
  blendViews, decode, decodeImages, instanceData, nearestView, stripRow, viewDir, FLAG_BLEND, FLAG_DEBUG_CARD, FLAG_PARALLAX, FLAG_STRIPS,
  WebGL2ImpostorRenderer, WebGPUImpostorRenderer, type DrawParams, type Impostor, type ImpostorImages,
} from "../src/index";
import * as THREE from "three/webgpu";
import { GLTFLoader } from "three/addons/loaders/GLTFLoader.js";
import { KTX2Loader } from "three/addons/loaders/KTX2Loader.js";
import basisTranscoderUrl from "three/examples/jsm/libs/basis/basis_transcoder.js?url";
import { OctimLoaderPlugin, createImpostorMaterial, setInstances } from "../src/three";
import { float, floor, int, sRGBTransferOETF, texture, uniform, uv, vec2, vec4 } from "three/tsl";

type View = {
  api: string; canvas: HTMLCanvasElement; render(p: DrawParams): void; setInstances(d: Float32Array): void;
  /** Atlas cell (i, j) as an image, for files whose atlases only live on the GPU (KTX2). */
  cell?(i: number, j: number, size: number): Promise<ImageBitmap>;
};
const q = new URLSearchParams(location.search);
const $ = <T extends HTMLElement>(id: string) => document.getElementById(id) as T;
const BG = [0.114, 0.133, 0.188];

function perspective(fovy: number, aspect: number, near: number, far: number, zeroToOne: boolean) {
  const f = 1 / Math.tan(fovy / 2), m = new Float32Array(16);
  m[0] = f / aspect; m[5] = f; m[11] = -1;
  m[10] = zeroToOne ? far / (near - far) : (far + near) / (near - far);
  m[14] = zeroToOne ? (far * near) / (near - far) : (2 * far * near) / (near - far);
  return m;
}
function lookAt(eye: number[], target: number[]) {
  const sub = (a: number[], b: number[]) => a.map((v, i) => v - b[i]);
  const norm = (a: number[]) => { const l = Math.hypot(...a); return a.map((v) => v / l); };
  const cross = (a: number[], b: number[]) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const dot = (a: number[], b: number[]) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const z = norm(sub(eye, target)), x = norm(cross([0, 1, 0], z)), y = cross(z, x);
  return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, -dot(x, eye), -dot(y, eye), -dot(z, eye), 1]);
}
function mul(a: Float32Array, b: Float32Array) {
  const m = new Float32Array(16);
  for (let c = 0; c < 4; c++) for (let r = 0; r < 4; r++) for (let k = 0; k < 4; k++) m[c * 4 + r] += a[k * 4 + r] * b[c * 4 + k];
  return m;
}

async function webgpuView(canvas: HTMLCanvasElement, imp: Impostor, images: ImpostorImages): Promise<View> {
  const adapter = await navigator.gpu?.requestAdapter();
  if (!adapter) throw new Error("WebGPU not available");
  const device = await adapter.requestDevice();
  const ctx = canvas.getContext("webgpu")!;
  const format = navigator.gpu.getPreferredCanvasFormat();
  ctx.configure({ device, format, alphaMode: "opaque" });
  const r = await WebGPUImpostorRenderer.create(device, format, imp, images);
  let depth: GPUTexture | null = null;
  return {
    api: "WebGPU", canvas, setInstances: (d) => r.setInstances(d),
    render(p) {
      if (!depth || depth.width !== canvas.width || depth.height !== canvas.height) {
        depth?.destroy();
        depth = device.createTexture({ size: [canvas.width, canvas.height], format: "depth24plus", usage: GPUTextureUsage.RENDER_ATTACHMENT });
      }
      const enc = device.createCommandEncoder();
      const pass = enc.beginRenderPass({
        colorAttachments: [{ view: ctx.getCurrentTexture().createView(), loadOp: "clear", storeOp: "store", clearValue: [...BG, 1] }],
        depthStencilAttachment: { view: depth.createView(), depthLoadOp: "clear", depthStoreOp: "store", depthClearValue: 1 },
      });
      r.draw(pass, p);
      pass.end();
      device.queue.submit([enc.finish()]);
    },
  };
}

function webgl2View(canvas: HTMLCanvasElement, imp: Impostor, images: ImpostorImages): View {
  const gl = canvas.getContext("webgl2", { antialias: false, preserveDrawingBuffer: true });
  if (!gl) throw new Error("WebGL2 not available");
  const r = new WebGL2ImpostorRenderer(gl, imp, images);
  return {
    api: "WebGL2", canvas, setInstances: (d) => r.setInstances(d),
    render(p) {
      gl.viewport(0, 0, canvas.width, canvas.height);
      gl.clearColor(BG[0], BG[1], BG[2], 1);
      gl.enable(gl.DEPTH_TEST);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
      r.draw(p);
    },
  };
}

/** three.js adapter path: GLTFLoader + OctimLoaderPlugin on WebGPURenderer (forceWebGL for its WebGL2 backend). */
async function threeView(canvas: HTMLCanvasElement, imp: Impostor, buffer: ArrayBuffer, forceWebGL: boolean): Promise<View> {
  const renderer = new THREE.WebGPURenderer({ canvas, forceWebGL, antialias: false });
  await renderer.init();
  const ktx2 = new KTX2Loader().setTranscoderPath(basisTranscoderUrl.replace(/[^/]*$/, "")).detectSupport(renderer);
  const gltf = await new GLTFLoader().setKTX2Loader(ktx2).register((parser) => new OctimLoaderPlugin(parser) as any).parseAsync(buffer, "");
  const scene = new THREE.Scene();
  scene.background = new THREE.Color().setRGB(BG[0], BG[1], BG[2], THREE.SRGBColorSpace);
  scene.add(gltf.scene);
  scene.updateMatrixWorld();
  const mesh = gltf.scene.getObjectByProperty("type", "Mesh") as THREE.Mesh;
  const origin = mesh.getWorldPosition(new THREE.Vector3());
  const camera = new THREE.PerspectiveCamera(0.8 * (180 / Math.PI), 1, imp.radius * 0.05, imp.radius * 400);
  const grid = new THREE.GridHelper(1, 20, 0x5a6478, 0x343c4e); // unit size, scaled to the instance field
  grid.position.set(imp.center[0], imp.center[1] - imp.radius, imp.center[2]);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(imp.radius * 0.06), new THREE.MeshBasicNodeMaterial());
  // old look: 0.35 ambient + 0.8 x intensity diffuse; three's Lambert divides by pi, hence the pi factors
  const lamp = new THREE.PointLight(0xffffff, 1, 0, 0);
  bulb.add(lamp);
  scene.add(grid, bulb, new THREE.AmbientLight(0xffffff, 0.35 * Math.PI));
  (window as any).octimThree = { renderer, scene, camera, mesh }; // console debugging
  let flags = FLAG_BLEND | FLAG_STRIPS | FLAG_PARALLAX; // the plugin's default material
  // panel preview: draw one atlas cell to a render target and read it back (same page maths as the material)
  const albedo = mesh.userData.octimTextures.albedo as THREE.Texture, P = imp.pageCells ?? imp.grid;
  const cellIJ = uniform(new THREE.Vector2()), page = floor(cellIJ.div(P)), local = cellIJ.sub(page.mul(P));
  const s = texture(albedo, vec2(local.x.add(uv().x).div(P), float(1).sub(local.y.add(uv().y).div(P)))).level(float(0));
  const sample = (albedo as any).isCompressedArrayTexture ? s.depth(int(page.y.mul(Math.ceil(imp.grid / P)).add(page.x))) : s;
  const cellMat = new THREE.MeshBasicNodeMaterial({ transparent: true, blending: THREE.NoBlending });
  cellMat.colorNode = vec4(sRGBTransferOETF(sample.rgb), sample.a); // the target has no colour space: encode here
  const cellScene = new THREE.Scene().add(new THREE.Mesh(new THREE.PlaneGeometry(2, 2), cellMat));
  const cellCam = new THREE.OrthographicCamera(-1, 1, 1, -1, 0, 1);
  return {
    api: forceWebGL ? "three/WebGL2" : "three/WebGPU", canvas,
    async cell(i, j, size) {
      const rt = new THREE.RenderTarget(size, size);
      cellIJ.value.set(i, j);
      renderer.setRenderTarget(rt);
      renderer.render(cellScene, cellCam);
      renderer.setRenderTarget(null);
      const px = new Uint8ClampedArray((await renderer.readRenderTargetPixelsAsync(rt, 0, 0, size, size)).buffer);
      rt.dispose();
      const img = new ImageData(px, size, size);
      return createImageBitmap(img, { imageOrientation: forceWebGL ? "flipY" : "from-image" }); // WebGL reads rows bottom-up
    },
    setInstances(d) { // demo instances are world capture centers; the mesh wants its local space
      const local = d.slice();
      for (let i = 0; i < local.length; i += 4) { local[i] -= origin.x; local[i + 1] -= origin.y; local[i + 2] -= origin.z; }
      setInstances(mesh, local);
      grid.scale.setScalar(Math.max(Math.sqrt(d.length / 4), 2) * imp.radius * 2.2);
    },
    render(p) {
      const f = p.flags ?? flags;
      if (f !== flags) { // options are compiled into the material
        flags = f;
        (mesh.material as THREE.Material).dispose();
        mesh.material = createImpostorMaterial(imp, mesh.userData.octimTextures, { blend: !!(f & FLAG_BLEND), strips: !!(f & FLAG_STRIPS), parallax: !!(f & FLAG_PARALLAX), debugCard: !!(f & FLAG_DEBUG_CARD) });
      }
      const size = renderer.getSize(new THREE.Vector2());
      if (size.x !== canvas.width || size.y !== canvas.height) renderer.setSize(canvas.width, canvas.height, false);
      camera.aspect = canvas.width / canvas.height;
      camera.updateProjectionMatrix();
      camera.position.fromArray(p.cameraPosition as number[]);
      camera.lookAt(...imp.center);
      const a = performance.now() / 1500, [cx, cy, cz] = imp.center;
      const field = grid.scale.x; // orbit and height follow the instance field so far impostors are not lit at grazing angles
      const orbit = Math.max(imp.radius * 2, field * 0.3), height = Math.max(imp.radius * 1.5, field * 0.25);
      bulb.position.set(cx + Math.cos(a) * orbit, cy + height, cz + Math.sin(a) * orbit);
      bulb.scale.setScalar(Math.max(1, field / (imp.radius * 20)));
      (bulb.material as THREE.MeshBasicNodeMaterial).color.set($<HTMLInputElement>("lightColor").value);
      lamp.color.copy((bulb.material as THREE.MeshBasicNodeMaterial).color);
      lamp.intensity = Number($<HTMLInputElement>("lightIntensity").value) * 0.8 * Math.PI;
      renderer.render(scene, camera);
    },
  };
}

async function load(buffer: ArrayBuffer) {
  const imp = decode(buffer);
  const images = imp.version >= 2 ? null : await decodeImages(imp); // v2 (KTX2, pages): only the three.js adapter loads it
  const need = () => images ?? (() => { throw new Error("v2 (KTX2) file: use ?api=three or three-webgl"); })();
  const apis = q.has("compare") ? (q.get("compare") || "webgpu,webgl2").split(",") : [q.get("api") ?? (images ? "webgpu" : "three")];
  $("views").replaceChildren();
  gpuCell.key = ""; // a new file: drop the read-back cell
  const views: View[] = [];
  for (const api of apis) {
    const canvas = document.createElement("canvas");
    $("views").append(canvas);
    try {
      views.push(api.startsWith("three") ? await threeView(canvas, imp, buffer, api === "three-webgl")
        : api === "webgl2" ? webgl2View(canvas, imp, need()) : await webgpuView(canvas, imp, need()));
    } catch (e) {
      if (api !== "webgpu" || q.has("compare")) throw e;
      console.warn("WebGPU failed, falling back to WebGL2:", e);
      const fresh = document.createElement("canvas"); // a canvas keeps its first context type
      canvas.replaceWith(fresh);
      views.push(webgl2View(fresh, imp, need()));
    }
  }
  return { imp, images, views };
}

let state: Awaited<ReturnType<typeof load>>;
let [yaw, pitch, dist] = (q.get("cam") ?? "0.6,0.25,0").split(",").map(Number);
let frames = 0, last = performance.now(), fps = 0;

function instances(imp: Impostor) {
  const n = Math.round(Math.sqrt(Number($<HTMLSelectElement>("count").value)));
  const step = imp.radius * 2.2, pos: number[][] = [];
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++)
    pos.push([imp.center[0] + (i - (n - 1) / 2) * step, imp.center[1], imp.center[2] + (j - (n - 1) / 2) * step]);
  return instanceData(pos);
}

function frame() {
  const { imp, views } = state;
  if ($<HTMLInputElement>("spin").checked) yaw += 0.004;
  const d = dist || imp.radius * 4, t = imp.center;
  const eye = [t[0] + d * Math.cos(pitch) * Math.sin(yaw), t[1] + d * Math.sin(pitch), t[2] + d * Math.cos(pitch) * Math.cos(yaw)];
  const flags = ($<HTMLInputElement>("blend").checked ? FLAG_BLEND : 0) | ($<HTMLInputElement>("strips").checked ? FLAG_STRIPS : 0)
    | ($<HTMLInputElement>("parallax").checked ? FLAG_PARALLAX : 0) | ($<HTMLInputElement>("card").checked ? FLAG_DEBUG_CARD : 0);
  for (const v of views) {
    const c = v.canvas;
    const w = Math.round(c.clientWidth * devicePixelRatio), h = Math.round(c.clientHeight * devicePixelRatio);
    if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
    const proj = perspective(0.8, w / h, imp.radius * 0.05, imp.radius * 400, v.api === "WebGPU");
    v.render({ viewProj: mul(proj, lookAt(eye, [...t])), cameraPosition: eye, flags });
  }
  const preview = $<HTMLInputElement>("preview").checked;
  $("cell").style.display = preview ? "" : "none"; // #cell sets display, which beats the hidden attribute
  const cellInfo = preview ? drawCell(imp, state.images, eye.map((v, k) => v - t[k])) : "";
  const pov = $<HTMLInputElement>("pov").checked;
  $("povs").style.display = pov ? "" : "none";
  const povInfo = pov ? drawPovs(imp, eye.map((v, k) => v - t[k])) : "";
  frames++;
  const now = performance.now();
  if (now - last > 500) { fps = (frames * 1000) / (now - last); frames = 0; last = now; }
  $("stats").textContent = `${views.map((v) => v.api).join(" | ")}  ${fps.toFixed(0)} fps\n${imp.grid}x${imp.grid} ${imp.layout}, R ${imp.radius.toFixed(2)}${cellInfo}${povInfo}`;
  if (!q.has("static")) requestAnimationFrame(frame);
}

const gpuCell: { key: string; img: ImageBitmap | null } = { key: "", img: null };
/** Panel preview: the atlas cell of the view nearest to the camera, with its baked strips on top. */
function drawCell(imp: Impostor, images: ImpostorImages | null, toward: number[]) {
  const len = Math.hypot(...toward), [i, j] = nearestView(imp, toward.map((v) => v / len));
  const canvas = $<HTMLCanvasElement>("cell"), ctx = canvas.getContext("2d")!, W = canvas.width;
  const n = imp.grid, view = j * n + i;
  ctx.clearRect(0, 0, W, W);
  if (images) {
    const S = images.albedo.width / n;
    ctx.drawImage(images.albedo, i * S, (n - 1 - j) * S, S, S, 0, 0, W, W); // j = 0 is the bottom image row
  } else { // KTX2 atlases live on the GPU: read the cell back once per view change
    const key = `${i},${j}`, v = state.views.find((v) => v.cell);
    if (gpuCell.key === key && gpuCell.img) ctx.drawImage(gpuCell.img, 0, 0, W, W);
    else if (gpuCell.key !== key && v) {
      gpuCell.key = key;
      gpuCell.img = null;
      v.cell!(i, j, W).then((img) => { if (gpuCell.key === key) gpuCell.img = img; });
    }
  }
  ctx.fillStyle = "rgba(255,140,25,0.25)";
  ctx.strokeStyle = "rgba(255,140,25,0.95)";
  ctx.lineWidth = 2;
  let area = 0;
  for (let row = 0; row < 8; row++) {
    const e = stripRow(imp, view, row);
    if (!e) continue;
    area += (e[1] - e[0]) / 8;
    const y = W * (1 - (row + 1) / 8);
    ctx.fillRect(e[0] * W, y, (e[1] - e[0]) * W, W / 8);
    ctx.strokeRect(e[0] * W + 1, y + 1, (e[1] - e[0]) * W - 2, W / 8 - 2);
  }
  return `
view (${i}, ${j}): strips ${(area * 100).toFixed(0)}% of card`;
}

/** Debug: the baked view directions on a unit sphere seen from a fixed angle, the camera direction (cyan),
 *  the 3 blended views (orange, size = weight) and the nearest one (white ring). Back-facing dots are dimmed. */
function drawPovs(imp: Impostor, toward: number[]) {
  const canvas = $<HTMLCanvasElement>("povs"), ctx = canvas.getContext("2d")!, W = canvas.width, r = W * 0.36;
  const len = Math.hypot(...toward), d = toward.map((v) => v / len);
  const [ca, sa, cb, sb] = [Math.cos(-0.9), Math.sin(-0.9), Math.cos(0.45), Math.sin(0.45)]; // fixed yaw / pitch, ~90° off the default camera
  const project = ([x, y, z]: number[]) => {
    const x1 = x * ca - z * sa, z1 = x * sa + z * ca;
    return { x: W / 2 + x1 * r, y: W * 0.6 - (y * cb - z1 * sb) * r, front: z1 * cb + y * sb >= -0.05 };
  };
  const n = imp.grid, at = (i: number, j: number) => project(viewDir(imp, i, j));
  const line = (a: { x: number; y: number }, b: { x: number; y: number }) => { ctx.moveTo(a.x, a.y); ctx.lineTo(b.x, b.y); };
  ctx.clearRect(0, 0, W, W);
  ctx.lineWidth = 1;
  ctx.strokeStyle = "#ffffff33"; // equator
  ctx.beginPath();
  for (let k = 0; k <= 64; k++) { const p = project([Math.cos(k / 10.186), 0, Math.sin(k / 10.186)]); k ? ctx.lineTo(p.x, p.y) : ctx.moveTo(p.x, p.y); }
  ctx.stroke();
  ctx.strokeStyle = "#ffffff18"; // grid neighbours
  ctx.beginPath();
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) { if (i < n - 1) line(at(i, j), at(i + 1, j)); if (j < n - 1) line(at(i, j), at(i, j + 1)); }
  ctx.stroke();
  for (let i = 0; i < n; i++) for (let j = 0; j < n; j++) {
    const p = at(i, j);
    ctx.fillStyle = p.front ? "#d8dde8" : "#d8dde855";
    ctx.fillRect(p.x - 1.5, p.y - 1.5, 3, 3);
  }
  const { cells, weights } = blendViews(imp, d);
  ctx.fillStyle = "#ff8c19";
  cells.forEach(([i, j], k) => { const p = at(i, j); ctx.beginPath(); ctx.arc(p.x, p.y, 2 + 8 * weights[k], 0, 7); ctx.fill(); });
  const [ni, nj] = nearestView(imp, d), np = at(ni, nj);
  ctx.strokeStyle = "#fff";
  ctx.lineWidth = 2;
  ctx.beginPath(); ctx.arc(np.x, np.y, 12, 0, 7); ctx.stroke();
  const o = project([0, 0, 0]), c = project(d.map((v) => v * 1.3));
  ctx.strokeStyle = ctx.fillStyle = "#4fd6ff";
  ctx.beginPath(); line(o, c); ctx.stroke();
  ctx.beginPath(); ctx.arc(c.x, c.y, 4, 0, 7); ctx.fill();
  return `
blend ${cells.map(([i, j], k) => `(${i},${j}) ${weights[k].toFixed(2)}`).join("  ")}`;
}

/** Debug-card mode: share of the full card that the strips rasterize, and share that passes the alpha test. */
(window as any).octimCard = () => {
  const count = (strips: boolean) => {
    $<HTMLInputElement>("card").checked = true;
    $<HTMLInputElement>("strips").checked = strips;
    frame();
    const v = state.views[0], c = document.createElement("canvas");
    c.width = v.canvas.width; c.height = v.canvas.height;
    const ctx = c.getContext("2d")!;
    ctx.drawImage(v.canvas, 0, 0);
    const d = ctx.getImageData(0, 0, c.width, c.height).data;
    let red = 0, green = 0;
    for (let i = 0; i < d.length; i += 4) { if (d[i] > 180 && d[i + 1] < 100) red++; else if (d[i + 1] > 180 && d[i] < 100) green++; }
    return red + green;
  };
  const full = count(false), strips = count(true);
  $<HTMLInputElement>("card").checked = false;
  $<HTMLInputElement>("strips").checked = true;
  frame();
  return { fullCard: full, strips, share: strips / full };
};

/** Compare mode: share of pixels whose colour differs by more than 8/255 between the two views. */
(window as any).octimDiff = () => {
  frame();
  const [a, b] = state.views.map((v) => {
    const c = document.createElement("canvas");
    c.width = v.canvas.width; c.height = v.canvas.height;
    const ctx = c.getContext("2d")!;
    ctx.drawImage(v.canvas, 0, 0);
    return ctx.getImageData(0, 0, c.width, c.height).data;
  });
  const isBg = (d: Uint8ClampedArray, i: number) => Math.abs(d[i] - 29) + Math.abs(d[i + 1] - 34) + Math.abs(d[i + 2] - 48) <= 6;
  let differing = 0, covered = 0;
  for (let i = 0; i < a.length; i += 4) {
    if (!isBg(a, i) || !isBg(b, i)) covered++;
    if (Math.max(Math.abs(a[i] - b[i]), Math.abs(a[i + 1] - b[i + 1]), Math.abs(a[i + 2] - b[i + 2])) > 8) differing++;
  }
  return { pixels: a.length / 4, covered, differing, shareOfPixels: differing / (a.length / 4), shareOfCovered: differing / covered };
};

async function start(buffer: ArrayBuffer) {
  state = await load(buffer);
  const apply = () => state.views.forEach((v) => v.setInstances(instances(state.imp)));
  $("count").onchange = apply;
  apply();
  (window as any).octim = state;
  frame();
}

$("file").onchange = async (e) => {
  const f = (e.target as HTMLInputElement).files?.[0];
  if (f) await start(await f.arrayBuffer()).catch((e) => { $("stats").textContent = String(e); throw e; });
};
let drag: { x: number; y: number } | null = null;
addEventListener("pointerdown", (e) => { if ((e.target as HTMLElement).tagName === "CANVAS") drag = { x: e.clientX, y: e.clientY }; });
addEventListener("pointerup", () => (drag = null));
addEventListener("pointermove", (e) => {
  if (!drag) return;
  yaw -= (e.clientX - drag.x) * 0.01;
  pitch = Math.min(1.55, Math.max(-1.55, pitch + (e.clientY - drag.y) * 0.01));
  drag = { x: e.clientX, y: e.clientY };
  if (q.has("static")) frame();
});
addEventListener("wheel", (e) => {
  dist = (dist || state.imp.radius * 4) * (e.deltaY > 0 ? 1.1 : 0.9);
  if (q.has("static")) frame();
});
const sampleUrl = q.has("half") || (navigator as any).deviceMemory <= 4 ? halfUrl : fullUrl; // low-memory devices get the half-res file
start(await (await fetch(q.get("src") ?? sampleUrl)).arrayBuffer()).catch((e) => { $("stats").textContent = String(e); throw e; });
