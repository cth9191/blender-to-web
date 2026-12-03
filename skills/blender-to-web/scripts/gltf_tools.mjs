// node gltf_tools.mjs compress <in.glb> <out.glb> [webp]   meshopt (EXT_meshopt_compression + KHR_mesh_quantization); webp also converts textures
// node gltf_tools.mjs decode   <in.glb> <out.glb>          strip meshopt and quantization (Blender cannot import them: this is for the fresh-import proof)
// node gltf_tools.mjs stats    <in.glb> <root> <sec1,sec2,...>   JSON to stdout: triangles, draw calls, materials, textures, attributes, per-section boxes
//
// Install once in this folder: npm install
import { NodeIO, PropertyType } from '@gltf-transform/core';
import { ALL_EXTENSIONS } from '@gltf-transform/extensions';
import { meshopt, dequantize, getBounds, dedup, textureCompress } from '@gltf-transform/functions';
import { MeshoptEncoder, MeshoptDecoder } from 'meshoptimizer';
import fs from 'node:fs';

await MeshoptEncoder.ready; await MeshoptDecoder.ready;
const io = new NodeIO().registerExtensions(ALL_EXTENSIONS).registerDependencies({
  'meshopt.encoder': MeshoptEncoder, 'meshopt.decoder': MeshoptDecoder });
const [cmd, inp, out, ...rest] = process.argv.slice(2);
if (!cmd || !inp) { console.error('usage: node gltf_tools.mjs compress|decode|stats <in.glb> ...'); process.exit(2); }
const doc = await io.read(inp);

if (cmd === 'compress') {
  const steps = [dedup({ propertyTypes: [PropertyType.ACCESSOR, PropertyType.TEXTURE] })];
  if (rest.includes('webp')) {
    const sharp = (await import('sharp')).default;   // normal maps keep a higher quality: their errors show as lighting errors
    steps.push(textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^normalTexture$/, quality: 94 }),
               textureCompress({ encoder: sharp, targetFormat: 'webp', slots: /^(?!normalTexture$).*/, quality: 90 }));
  }
  steps.push(meshopt({ encoder: MeshoptEncoder, level: 'high' }));
  await doc.transform(...steps);
  await io.write(out, doc);
} else if (cmd === 'decode') {
  await doc.transform(dequantize());
  for (const e of doc.getRoot().listExtensionsUsed())
    if (['EXT_meshopt_compression', 'KHR_mesh_quantization'].includes(e.extensionName)) e.dispose();
  await io.write(out, doc);
} else if (cmd === 'stats') {
  const root = doc.getRoot();
  const sceneRoot = root.listNodes().find(n => n.getName() === out);
  if (!sceneRoot) { console.error(`no node named ${out}`); process.exit(1); }
  const secNames = (rest[0] || '').split(',').filter(Boolean);
  const triOf = prim => {
    const idx = prim.getIndices(); const pos = prim.getAttribute('POSITION');
    return Math.round((idx ? idx.getCount() : pos.getCount()) / 3);
  };
  const walk = (node, f) => { f(node); node.listChildren().forEach(c => walk(c, f)); };
  const r = a => a.map(v => +v.toFixed(4));
  const sections = {};
  for (const s of secNames) {
    const n = sceneRoot.listChildren().find(c => c.getName() === s);
    if (!n) { sections[s] = { missing: true }; continue; }
    let tris = 0, dc = 0, withPC = 0; const mats = new Set(); const pcs = new Set();
    walk(n, x => { const m = x.getMesh(); if (m) for (const p of m.listPrimitives()) {
      tris += triOf(p); dc++; mats.add(p.getMaterial()?.getName());
      const a = p.getAttribute('_PARTCOLOR');
      if (a) { withPC++; const el = []; for (let i = 0; i < a.getCount(); i++) { a.getElement(i, el); pcs.add(el.map(v => v.toFixed(2)).join(',')); } }
    } });
    const b = getBounds(n);
    sections[s] = { triangles: tris, draw_calls: dc, materials: [...mats], extras: n.getExtras(),
      partcolor_primitives: withPC, partcolor_distinct: pcs.size,
      bbox_min: r(b.min), bbox_max: r(b.max), centre: r(b.min.map((v, i) => (v + b.max[i]) / 2)) };
  }
  let tris = 0, dc = 0;
  for (const m of root.listMeshes()) for (const p of m.listPrimitives()) { tris += triOf(p); dc++; }
  const textures = root.listTextures().map(t => ({ name: t.getName(), mime: t.getMimeType(), size: t.getSize(), bytes: t.getImage()?.byteLength }));
  const attrs = new Set(); root.listMeshes().forEach(m => m.listPrimitives().forEach(p => p.listSemantics().forEach(s => attrs.add(s))));
  const b = getBounds(sceneRoot);
  console.log(JSON.stringify({
    bytes: fs.statSync(inp).size, triangles: tris, draw_calls: dc,
    materials: root.listMaterials().map(m => ({ name: m.getName(), emissive: m.getEmissiveFactor(), metallic: m.getMetallicFactor(), roughness: m.getRoughnessFactor() })),
    textures, texture_bytes: textures.reduce((a, t) => a + (t.bytes || 0), 0), attributes: [...attrs],
    extensions: root.listExtensionsUsed().map(e => e.extensionName),
    animations: root.listAnimations().map(a => a.getName()), skins: root.listSkins().length,
    bbox_min: r(b.min), bbox_max: r(b.max),
    root_children: sceneRoot.listChildren().map(c => c.getName()), sections }, null, 1));
} else { console.error('unknown command', cmd); process.exit(2); }
