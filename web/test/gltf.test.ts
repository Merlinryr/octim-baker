import { readFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { expect, it } from "vitest";
import { decode, decodeGltf } from "../src/decode";

const glb = readFileSync(fileURLToPath(new URL("../../spec/samples/octim_gnome.glb", import.meta.url)));

it("decodeGltf (loader plugin path) matches decode on JSON + buffer 0", () => {
  const buffer = glb.buffer.slice(glb.byteOffset, glb.byteOffset + glb.byteLength) as ArrayBuffer;
  const jsonLength = new DataView(buffer).getUint32(12, true);
  const json = JSON.parse(new TextDecoder().decode(new Uint8Array(buffer, 20, jsonLength)));
  const bin = buffer.slice(20 + jsonLength + 8); // what GLTFLoader hands out as buffer 0
  const { albedo, normalDepth, ...a } = decodeGltf(json, bin);
  const { albedo: _a, normalDepth: _n, ...b } = decode(buffer);
  expect(a).toEqual(b);
  expect(albedo[0].size).toBe(_a[0].size);
});
