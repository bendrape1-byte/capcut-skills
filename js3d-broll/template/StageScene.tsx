// js3d-broll template: a stage. Objects, numbers, words and simple characters on a flat backdrop colour, lit, with
// soft shadows on the floor - rendered fast (rasterised, nothing traced): every frame is the mean of N passes, each
// with its own point on the key light (soft shadow), sky direction (contact shadow), lens point (depth of field),
// sub-pixel offset and shutter time. Glass is three's own screen-space transmission.
// Copy this file to ~/claude-code/animations/src/<Client>/<Name>.tsx, keep stage() and the helpers, replace build().
// Made from three approved Spencer clips (2026-11-29): Tanks3D.tsx, Demon3D.tsx, Average3D.tsx in src/Spen/.
// Units: about 10 cm, y up, the floor at y = 0, the camera on +z.
import React, { useLayoutEffect, useRef } from "react";
import * as THREE from "three";
import { RoundedBoxGeometry } from "three/examples/jsm/geometries/RoundedBoxGeometry.js";
import { FullScreenQuad } from "three/examples/jsm/postprocessing/Pass.js";
import { AbsoluteFill, cancelRender, continueRender, delayRender, staticFile, useCurrentFrame } from "remotion";

// ---- the client's values
const W = 1920, H = 1080;                                   // 1080 x 1920 for 9:16: swap them, nothing else depends on it
const BACKDROP = "#DD4FE0";                                 // the flat colour behind everything (here: Spen magenta)
const FONT = { family: "GCVank", file: "spen/gcvank.otf" }; // display font for words and numbers, in public/

// ---- helpers (keep)
const TAU = Math.PI * 2, rad = (d: number) => (d * Math.PI) / 180;
const cl = (v: number) => Math.min(1, Math.max(0, v)), ramp = (f: number, a: number, b: number) => cl((f - a) / (b - a));
const ease = (v: number) => v * v * (3 - 2 * v), mix = (a: number, b: number, p: number) => a + (b - a) * p;
/** 0 -> 1 with an overshoot: something popping in. Use on a 0..1 ramp. */
const pop = (v: number) => (v <= 0 ? 0 : 1 + 2.70158 * (v - 1) ** 3 + 1.70158 * (v - 1) ** 2);
/** 0 -> 1, past it, then settling: what a hit does. dt = frames since the hit; tau = how fast it dies, w = how fast it rings */
const spring = (dt: number, tau = 2.6, w = 0.85) => (dt <= 0 ? 0 : 1 - Math.exp(-dt / tau) * Math.cos(dt * w));
const halton = (i: number, b: number) => { let f = 1, r = 0; while (i > 0) { f /= b; r += f * (i % b); i = Math.floor(i / b); } return r; };
const V = (x = 0, y = 0, z = 0) => new THREE.Vector3(x, y, z);
const mesh = (g: THREE.BufferGeometry, m: THREE.Material, x = 0, y = 0, z = 0) => { const o = new THREE.Mesh(g, m); o.position.set(x, y, z); o.castShadow = true; return o; };
/** scale an object in with a pop; p is a 0..1 ramp, 0 hides it */
const show = (o: THREE.Object3D, p: number) => { o.visible = p > 0; o.scale.setScalar(Math.max(0.001, pop(p))); };

function label(text: string) {
  const px = 240, c = document.createElement("canvas"), g = c.getContext("2d")!;
  g.font = `${px}px ${FONT.family}`;
  c.width = Math.ceil(g.measureText(text).width) + 48; c.height = Math.ceil(px * 1.2);
  g.font = `${px}px ${FONT.family}`; g.fillStyle = "#fff"; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, c.width / 2, c.height / 2 + px * 0.05);
  const tex = new THREE.CanvasTexture(c); tex.colorSpace = THREE.SRGBColorSpace; tex.anisotropy = 8;
  return { tex, aspect: c.width / c.height };
}
/** standing letters with thickness, h tall: the same cut-out plane stacked, the ones behind the front darker.
 * layers 12 for a big number, 3-5 for a small label. It casts a letter-shaped shadow. */
function word(text: string, h: number, layers = 12, side = 0x8f78aa) {
  const { tex, aspect } = label(text), g = new THREE.Group(), geo = new THREE.PlaneGeometry(h * aspect, h);
  for (let i = 0; i < layers; i++) {
    const front = i === layers - 1;
    const p = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: tex, alphaTest: 0.5, color: front ? 0xffffff : side, roughness: 0.55, side: THREE.DoubleSide }));
    p.position.z = (i - (layers - 1)) * 0.016; p.castShadow = front || i === 0; g.add(p);
  }
  return g;
}
/** a glossy material with a number or letter printed on it (one texture on every face of a box) */
function printed(text: string, paper = "#f7f2ee", inkColor = "#1c1622") {
  const c = document.createElement("canvas"), g = c.getContext("2d")!; c.width = c.height = 512;
  g.fillStyle = paper; g.fillRect(0, 0, 512, 512); g.fillStyle = inkColor; g.font = `400px ${FONT.family}`; g.textAlign = "center"; g.textBaseline = "middle"; g.fillText(text, 256, 276);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 8;
  return new THREE.MeshPhysicalMaterial({ map: t, roughness: 0.3, clearcoat: 0.7, clearcoatRoughness: 0.15 });
}
// materials that read well on a saturated backdrop
const MAT = {
  glass: () => new THREE.MeshPhysicalMaterial({ color: 0xffffff, transmission: 1, thickness: 0.5, ior: 1.45, roughness: 0.04, envMapIntensity: 1.6, attenuationColor: new THREE.Color(0.93, 0.86, 1), attenuationDistance: 3 }),
  milk: () => new THREE.MeshPhysicalMaterial({ color: 0xfff1fa, roughness: 0.22, clearcoat: 0.6, emissive: new THREE.Color(1, 0.84, 0.97), emissiveIntensity: 0.3 }),   // a liquid or a lit cell: glows a little
  clay: (c: number, rough = 0.5) => new THREE.MeshPhysicalMaterial({ color: c, roughness: rough, clearcoat: 0.3, clearcoatRoughness: 0.45 }),                          // characters, soft things
  gloss: (c: number) => new THREE.MeshPhysicalMaterial({ color: c, roughness: 0.28, clearcoat: 0.8 }),                                                               // 0xe0121e: the one red accent
  graphite: () => new THREE.MeshPhysicalMaterial({ color: 0x1c1622, roughness: 0.35, clearcoat: 0.5 }),
  metal: (c = 0xcfcfd6) => new THREE.MeshPhysicalMaterial({ color: c, metalness: 1, roughness: 0.25 }),                                                             // 0xf2b53c = gold
  ink: () => new THREE.MeshStandardMaterial({ color: 0x140c1a, roughness: 0.6 }),                                                                                    // eyes, mouths, ticks
};

/** the room that glass and gloss reflect: dark, the backdrop colour below, two strip lights, a soft top and a low light
 * card in front (an upright glossy face seen from above mirrors what lies in front of it: that card is its sheen) */
function room(renderer: THREE.WebGLRenderer) {
  const w = 512, h = 256, d = new Float32Array(w * h * 4), m = new THREE.Color(BACKDROP).toArray(), sm = (v: number) => { const c = cl(v); return c * c * (3 - 2 * c); };
  for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) {
    const el = ((j + 0.5) / h - 0.5) * 180, lon = ((i + 0.5) / w - 0.5) * 360, az = ((lon - 90 + 540) % 360) - 180;   // 0 = at the camera
    const c = [0.06, 0.05, 0.08].map((v, q) => v + (m[q] * 0.8 - v) * sm((-el - 4) / 14));
    const add = (k: number, l: number) => { for (let q = 0; q < 3; q++) c[q] += (l - c[q]) * k; };
    for (const [ac, l] of [[-58, 7], [54, 4.5]]) add(sm((9 - Math.abs(az - ac)) / 6) * sm((48 - Math.abs(el - 12)) / 8), l);
    add(sm((26 - Math.abs(az - 2)) / 18) * sm((13 - Math.abs(el + 15)) / 9), 6);
    add(sm((el - 58) / 12), 3);
    d.set([c[0], c[1], c[2], 1], (j * w + i) * 4);
  }
  const t = new THREE.DataTexture(d, w, h, THREE.RGBAFormat, THREE.FloatType);
  t.mapping = THREE.EquirectangularReflectionMapping; t.colorSpace = THREE.LinearSRGBColorSpace; t.needsUpdate = true;
  return new THREE.PMREMGenerator(renderer).fromEquirectangular(t).texture;
}

type Shot = { tgt: THREE.Vector3; pos: THREE.Vector3 };
/** camera on a sphere around tgt: az 0 = straight in front, + = from the right; el = how far above; dist in units */
const orbit = (tgt: THREE.Vector3, az: number, el: number, dist: number): Shot =>
  ({ tgt, pos: tgt.clone().add(V(Math.sin(rad(az)) * Math.cos(rad(el)), Math.sin(rad(el)), Math.cos(rad(az)) * Math.cos(rad(el))).multiplyScalar(dist)) });

/** The renderer (keep). Returns the scene to fill and frame(fr, passes, update, shot): update(t) poses everything for
 * time t in frames (t is fractional: each pass has its own moment inside the shutter), shot(t) gives the camera. */
async function stage(canvas: HTMLCanvasElement) {
  if (FONT.file) document.fonts.add(await new FontFace(FONT.family, `url(${staticFile(FONT.file)})`).load());
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: "high-performance" });
  renderer.setSize(W, H, false); renderer.autoClear = false; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFShadowMap;
  renderer.debug.onShaderError = (gl, _p, vs, fs) => { throw new Error("shader: " + gl.getShaderInfoLog(vs) + gl.getShaderInfoLog(fs)); };
  const scene = new THREE.Scene();
  scene.environment = room(renderer); scene.environmentIntensity = 0.7;
  // The backdrop is the scene's background, not a manual clear: with autoClear off, three clears the buffer the glass
  // looks through with whatever the shadow pass left as clear colour (white), and all glass turns milky.
  scene.background = new THREE.Color(BACKDROP);
  // the floor only takes shadows, so the backdrop stays one flat colour
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(80, 80), new THREE.ShadowMaterial({ color: 0x25033a, opacity: 0.64 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true; floor.renderOrder = 1; scene.add(floor);

  const key = new THREE.DirectionalLight(0xfff4ea, 2.4), sky = new THREE.DirectionalLight(0xf0e6ff, 0.9);
  for (const [l, size] of [[key, 4096], [sky, 2048]] as const) {
    l.castShadow = true; l.shadow.mapSize.set(size, size); l.shadow.bias = -0.0004; l.shadow.normalBias = 0.02;
    Object.assign(l.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 }); l.shadow.camera.updateProjectionMatrix();   // everything that casts a shadow must sit within 9 units of (0, 0.8, 0)
    l.target.position.set(0, 0.8, 0); scene.add(l, l.target);
  }
  scene.add(new THREE.HemisphereLight(0xffffff, new THREE.Color(BACKDROP), 0.55));          // the coloured floor lights everything from below
  const K0 = V(-9, 8, 3), ku = V(1, 0, 0).cross(K0).normalize(), kv = K0.clone().cross(ku).normalize();   // key from the left: shadows fall to the right, in view
  const cam = new THREE.PerspectiveCamera(30, W / H, 0.5, 200);

  const rtMain = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType }), rtAcc = new THREE.WebGLRenderTarget(W, H, { type: THREE.HalfFloatType, depthBuffer: false, generateMipmaps: true, minFilter: THREE.LinearMipmapLinearFilter });
  const vs = "varying vec2 u; void main(){ u = uv; gl_Position = vec4(position.xy, 0., 1.); }";
  const acc = new FullScreenQuad(new THREE.ShaderMaterial({ uniforms: { t: { value: rtMain.texture }, k: { value: 1 } }, vertexShader: vs, depthTest: false, depthWrite: false, transparent: true, blending: THREE.AdditiveBlending,
    fragmentShader: "varying vec2 u; uniform sampler2D t; uniform float k; void main(){ gl_FragColor = vec4(texture2D(t, u).rgb * k, 1.); }" }));
  // output: glow from the frame's own mip chain, corner darkening, a curve that is the identity below 0.76 (the
  // backdrop keeps its colour in the middle of the frame) and rolls off above, sRGB, a little noise
  const out = new FullScreenQuad(new THREE.ShaderMaterial({ uniforms: { t: { value: rtAcc.texture }, seed: { value: 0 } }, vertexShader: vs, depthTest: false,
    fragmentShader: `varying vec2 u; uniform sampler2D t; uniform float seed;
      float h(vec2 p){ return fract(sin(dot(p, vec2(12.9898, 78.233)) + seed) * 43758.5453); }
      void main(){
        vec3 c = max(texture2D(t, u).rgb, 0.);
        vec3 g = textureLod(t, u, 3.).rgb * 0.3 + textureLod(t, u, 5.).rgb * 0.4 + textureLod(t, u, 7.).rgb * 0.3;
        c += 0.22 * max(g - 0.62, 0.);
        vec2 q = (u - vec2(0.5, 0.52)) * vec2(1.0, 0.72); c *= 1. - 0.5 * smoothstep(0.26, 0.8, length(q));
        float p = max(c.r, max(c.g, c.b)), s = 0.76, d = 1. - s;
        if (p > s) { float n = 1. - d * d / (p + d - s); c *= n / p; c = mix(c, vec3(n), 1. - 1. / (0.15 * (p - n) + 1.)); }
        c = mix(c * 12.92, 1.055 * pow(c, vec3(1. / 2.4)) - 0.055, step(0.0031308, c));
        gl_FragColor = vec4(c + (h(gl_FragCoord.xy) - 0.5) * 0.022, 1.);
      }` }));

  function frame(fr: number, passes: number, update: (t: number) => void, shot: (t: number) => Shot) {
    renderer.setRenderTarget(rtAcc); renderer.setClearColor(0x000000, 0); renderer.clear();
    for (let i = 0; i < passes; i++) {
      const hs = (b: number) => halton(i + 1, b), t = fr + ((i + hs(2)) / passes - 0.5) * 0.5;      // shutter 0.5, centred on the frame
      update(t);
      const c = shot(t), fwd = c.tgt.clone().sub(c.pos).normalize(), right = fwd.clone().cross(V(0, 1, 0)).normalize(), up = right.clone().cross(fwd);
      const lr = 0.03 * Math.sqrt(hs(3)), la = TAU * hs(5);                                          // a point on the lens; focus is on tgt
      cam.position.copy(c.pos).addScaledVector(right, lr * Math.cos(la)).addScaledVector(up, lr * Math.sin(la)); cam.lookAt(c.tgt);
      cam.setViewOffset(W, H, hs(7) - 0.5, hs(11) - 0.5, W, H);
      const kr = 1.1 * Math.sqrt(hs(13)), ka = TAU * hs(17);                                         // a point on the key light's disk
      key.position.copy(K0).addScaledVector(ku, kr * Math.cos(ka)).addScaledVector(kv, kr * Math.sin(ka));
      const sr = Math.sqrt(hs(19)), sa = TAU * hs(23);                                               // a sky direction, more often from above
      sky.position.set(sr * Math.cos(sa), Math.sqrt(1 - sr * sr) + 0.05, sr * Math.sin(sa)).multiplyScalar(16).add(V(0, 0.8, 0));
      scene.updateMatrixWorld();
      renderer.setRenderTarget(rtMain); renderer.render(scene, cam);
      (acc.material as THREE.ShaderMaterial).uniforms.k.value = 1 / passes;
      renderer.setRenderTarget(rtAcc); acc.render(renderer);
    }
    (out.material as THREE.ShaderMaterial).uniforms.seed.value = (Math.floor(fr / 2) * 7.31) % 100;
    renderer.setRenderTarget(null); out.render(renderer);
  }
  return { scene, frame };
}

// ---- the scene (replace): one of each building block. A clay ball with a face, a numbered cube that lands on it,
// a glass tank that fills, a standing number. Cues in frames from the clip's start.
const CUE = { hit: 30, fill: 44, word: 62 }, FRAMES = 90;
async function build(canvas: HTMLCanvasElement) {
  const { scene, frame } = await stage(canvas);
  // a character is round shapes in one group that squashes, with a face of ink dots
  const blob = new THREE.Group(); scene.add(blob);
  blob.add(mesh(new THREE.SphereGeometry(1, 48, 32), MAT.clay(0x2a1638), 0, 1, 0));
  for (const s of [-1, 1]) { const e = mesh(new THREE.SphereGeometry(0.16, 16, 12), MAT.milk(), s * 0.36, 1.2, 0.86); e.castShadow = false; blob.add(e); }
  const cube = mesh(new RoundedBoxGeometry(1.5, 1.5, 1.5, 5, 0.14), printed("1")); cube.rotation.y = rad(9); scene.add(cube);
  // glass: one solid rounded block with the opaque liquid inside it, growing from its floor
  const LH = 2.3, liquid = mesh(new RoundedBoxGeometry(1.2, LH, 0.82, 4, 0.07).translate(0, LH / 2, 0), MAT.milk(), 3, 0.16, 0);
  scene.add(mesh(new RoundedBoxGeometry(1.5, 2.7, 1.1, 6, 0.13), MAT.glass(), 3, 1.35, 0), liquid);
  const num = word("80%", 0.74); num.position.set(3, 3.4, 0); scene.add(num);

  function update(t: number) {
    const s = mix(1, 0.55, spring(t - CUE.hit)), k = 1 / Math.sqrt(s);                    // squash keeps the volume: flatter means wider
    blob.scale.set(k, s, k);
    const u = (t - (CUE.hit - 9)) / 9;                                                    // nine frames of fall, landing on the cue
    cube.visible = u > 0; cube.position.set(0, 2 * s - 0.08 + 0.75 + (u < 1 ? 12 * (1 - u * u) : 0), 0);
    const lv = ease(ramp(t, CUE.fill, CUE.fill + 16)) * 0.8;
    liquid.visible = lv > 0.01; liquid.scale.y = Math.max(0.01, lv);
    show(num, ramp(t, CUE.word, CUE.word + 9));
  }
  // a slow arc is what makes it read as 3D; a hit shakes the target a little
  const shot = (t: number) => { const dt = t - CUE.hit, sh = dt > 0 ? 0.12 * Math.exp(-dt / 2.6) * Math.cos(dt * 2.1) : 0;
    return orbit(V(1.4, 1.45 + sh, 0), -14 + 22 * (t / FRAMES), 10, 12.5); };
  return (fr: number, passes: number) => frame(fr, passes, update, shot);
}

/** passes: renders averaged per frame (8-16 to judge layout and light, 24 for the clip) */
export const Js3dStage: React.FC<{ passes?: number }> = ({ passes = 24 }) => {
  const fr = useCurrentFrame();
  const canvas = useRef<HTMLCanvasElement>(null);
  const ctx = useRef<Promise<(fr: number, passes: number) => void> | null>(null);
  useLayoutEffect(() => {
    const h = delayRender(`stage frame ${fr}`);
    ctx.current ??= build(canvas.current!);
    ctx.current.then((render) => render(fr, passes)).then(() => continueRender(h)).catch((e) => cancelRender(e));
  }, [fr, passes]);
  return (
    <AbsoluteFill style={{ backgroundColor: BACKDROP }}>
      <canvas ref={canvas} width={W} height={H} style={{ width: "100%", height: "100%" }} />
    </AbsoluteFill>
  );
};
