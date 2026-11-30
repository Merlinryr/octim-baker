import { cardIndices, cardVertices, type DrawParams } from "./card";
import type { Impostor, ImpostorImages } from "./decode";
import { wgsl } from "./shaders";

const ALL_FLAGS = 7;

/** Draws instances of one impostor in a WebGPU render pass. */
export class WebGPUImpostorRenderer {
  private uniforms: GPUBuffer;
  private bindGroup: GPUBindGroup;
  private vertices: GPUBuffer;
  private indices: GPUBuffer;
  private instances: GPUBuffer | null = null;
  private count = 0;
  private data = new Float32Array(28);

  private constructor(private device: GPUDevice, private pipeline: GPURenderPipeline, private impostor: Impostor, textures: GPUTexture[]) {
    const buf = (data: ArrayBufferView & { byteLength: number }, usage: number) => {
      const b = device.createBuffer({ size: Math.max(16, (data.byteLength + 3) & ~3), usage: usage | GPUBufferUsage.COPY_DST });
      device.queue.writeBuffer(b, 0, data as BufferSource);
      return b;
    };
    this.uniforms = device.createBuffer({ size: 112, usage: GPUBufferUsage.UNIFORM | GPUBufferUsage.COPY_DST });
    this.vertices = buf(cardVertices, GPUBufferUsage.VERTEX);
    this.indices = buf(cardIndices, GPUBufferUsage.INDEX);
    this.bindGroup = device.createBindGroup({
      layout: pipeline.getBindGroupLayout(0),
      entries: [
        { binding: 0, resource: { buffer: this.uniforms } },
        { binding: 1, resource: { buffer: buf(impostor.strips, GPUBufferUsage.STORAGE) } },
        { binding: 2, resource: { buffer: buf(impostor.silhouette, GPUBufferUsage.STORAGE) } },
        { binding: 3, resource: textures[0].createView() },
        { binding: 4, resource: textures[1].createView() },
        { binding: 5, resource: device.createSampler({ magFilter: "linear", minFilter: "linear" }) },
      ],
    });
    this.setInstances(new Float32Array([...impostor.center, 1]));
  }

  static async create(device: GPUDevice, colorFormat: GPUTextureFormat, impostor: Impostor, images: ImpostorImages,
                      depthFormat: GPUTextureFormat = "depth24plus"): Promise<WebGPUImpostorRenderer> {
    if (images.depth) throw new Error("v2 depth atlas not supported by the M04 renderer yet: use the three.js adapter");
    const module = device.createShaderModule({ code: wgsl });
    const info = await module.getCompilationInfo();
    const errors = info.messages.filter((m) => m.type === "error");
    if (errors.length) throw new Error(`impostor WGSL: ${errors.map((m) => `${m.lineNum}: ${m.message}`).join("; ")}`);
    const pipeline = await device.createRenderPipelineAsync({
      layout: "auto",
      vertex: {
        module, entryPoint: "vs",
        buffers: [
          { arrayStride: 8, attributes: [{ shaderLocation: 0, offset: 0, format: "float32x2" }] },
          { arrayStride: 16, stepMode: "instance", attributes: [{ shaderLocation: 1, offset: 0, format: "float32x4" }] },
        ],
      },
      fragment: { module, entryPoint: "fs", targets: [{ format: colorFormat }] },
      primitive: { topology: "triangle-list", cullMode: "none" },
      depthStencil: { format: depthFormat, depthWriteEnabled: true, depthCompare: "less" },
    });
    const texture = (bitmap: ImageBitmap, format: GPUTextureFormat) => {
      const t = device.createTexture({
        size: [bitmap.width, bitmap.height], format,
        usage: GPUTextureUsage.TEXTURE_BINDING | GPUTextureUsage.COPY_DST | GPUTextureUsage.RENDER_ATTACHMENT,
      });
      device.queue.copyExternalImageToTexture({ source: bitmap }, { texture: t, premultipliedAlpha: false }, [bitmap.width, bitmap.height]);
      return t;
    };
    return new WebGPUImpostorRenderer(device, pipeline, impostor,
      [texture(images.albedo, "rgba8unorm-srgb"), texture(images.normalDepth, "rgba8unorm")]);
  }

  /** xyz + scale per instance (see instanceData). Default: one instance at the impostor's center. */
  setInstances(data: Float32Array) {
    this.instances?.destroy();
    this.instances = this.device.createBuffer({ size: Math.max(16, data.byteLength), usage: GPUBufferUsage.VERTEX | GPUBufferUsage.COPY_DST });
    this.device.queue.writeBuffer(this.instances, 0, data as BufferSource);
    this.count = data.length / 4;
  }

  draw(pass: GPURenderPassEncoder, p: DrawParams) {
    const d = this.data, imp = this.impostor, l = p.lightDir ?? [0.4, 1, 0.3];
    d.set(p.viewProj, 0);
    d.set([p.cameraPosition[0], p.cameraPosition[1], p.cameraPosition[2], imp.radius], 16);
    d.set([l[0], l[1], l[2], imp.grid], 20);
    d.set([imp.layout === "hemi" ? 0 : 1, imp.alphaCutoff, p.flags ?? ALL_FLAGS, 0], 24);
    this.device.queue.writeBuffer(this.uniforms, 0, d);
    pass.setPipeline(this.pipeline);
    pass.setBindGroup(0, this.bindGroup);
    pass.setVertexBuffer(0, this.vertices);
    pass.setVertexBuffer(1, this.instances!);
    pass.setIndexBuffer(this.indices, "uint16");
    pass.drawIndexed(cardIndices.length, this.count);
  }
}
