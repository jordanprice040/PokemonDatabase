// Reads the printed words on a photo, on this device. scan.js runs it as a worker, so the page stays quick while it works.
// Two small PaddleOCR models do the work: find.onnx marks where there is print, and read.onnx turns each marked line into text (English and Japanese). See reader/README.md.
importScripts('reader/ort.wasm.min.js')
const SIDE = 1280, MOST = 60      // the photo is searched at this size. Lines are then read from the photo itself, so small print stays sharp
const ON = .2, SURE = .4, GROW = 1.4      // the values PaddleOCR gives for this model
let ready
const load = () => ready ||= (async () => {
  ort.env.wasm.numThreads = 1; ort.env.wasm.wasmPaths = new URL('reader/', location).href
  const get = async f => { const r = await fetch('reader/' + f); if (!r.ok) throw Error(f); return r }, open = async f => ort.InferenceSession.create(new Uint8Array(await (await get(f)).arrayBuffer()), { executionProviders: ['wasm'] })
  const letters = ['', ...(await (await get('letters.txt')).text()).split(/\r?\n/), ' ']; return { letters, find: await open('find.onnx'), read: await open('read.onnx') }
})().catch(e => { ready = null; throw e })

const canvas = (w, h) => { const g = new OffscreenCanvas(w, h).getContext('2d', { willReadFrequently: true }); g.imageSmoothingQuality = 'high'; return g }
// Pixels as the models want them: blue, green, red, each as its own plane. w may be wider than the picture, and the rest stays 0.
function planes(g, w, h, mean, std, wide = w) {
  const p = g.getImageData(0, 0, w, h).data, out = new Float32Array(3 * wide * h), n = wide * h
  for (let y = 0, i = 0; y < h; y++) for (let x = 0, o = y * wide; x < w; x++, o++, i += 4) for (let c = 0; c < 3; c++) out[c * n + o] = (p[i + 2 - c] / 255 - mean[c]) / std[c]
  return new ort.Tensor('float32', out, [1, 3, h, wide])
}
// Each patch of marked pixels becomes a tilted box: its middle, its direction, and its length and height.
function patches(map, W, H) {
  const seen = new Uint8Array(W * H), stack = new Int32Array(W * H), out = []
  for (let s = 0; s < map.length; s++) {
    if (seen[s] || map[s] <= ON) continue
    let top = 0, n = 0, sum = 0, sx = 0, sy = 0, xx = 0, yy = 0, xy = 0; const at = []; stack[top++] = s; seen[s] = 1
    while (top) {
      const i = stack[--top], x = i % W, y = i / W | 0; n++; sum += map[i]; sx += x; sy += y; xx += x * x; yy += y * y; xy += x * y; at.push(i)
      for (let dy = -1; dy < 2; dy++) for (let dx = -1; dx < 2; dx++) { const a = x + dx, b = y + dy, j = b * W + a; if (a >= 0 && b >= 0 && a < W && b < H && !seen[j] && map[j] > ON) { seen[j] = 1; stack[top++] = j } }
    }
    if (n < 12 || sum / n < SURE) continue
    const mx = sx / n, my = sy / n; let turn = .5 * Math.atan2(2 * (xy / n - mx * my), xx / n - mx * mx - (yy / n - my * my)); const c = Math.cos(turn), d = Math.sin(turn); let l = 1e9, r = -1e9, t = 1e9, b = -1e9
    for (const i of at) { const x = i % W - mx, y = (i / W | 0) - my, u = x * c + y * d, v = y * c - x * d; if (u < l) l = u; if (u > r) r = u; if (v < t) t = v; if (v > b) b = v }
    const w = r - l + 1, h = b - t + 1, grow = w * h * GROW / (2 * (w + h)), cu = (l + r) / 2, cv = (t + b) / 2; if (h < 3) continue
    out.push({ x: mx + cu * c - cv * d + .5, y: my + cu * d + cv * c + .5, w: w + 2 * grow, h: h + 2 * grow, turn, n })
  }
  return out
}
async function line(m, img, b) {
  // A box that is nearly as tall as it is long has no clear direction, so it is read upright.
  let { x, y, w, h, turn } = b; if (w < 1.6 * h && Math.abs(turn) > .35) { const c = Math.abs(Math.cos(turn)), s = Math.abs(Math.sin(turn)); [w, h] = [w * c + h * s, w * s + h * c]; turn = 0 }
  const W = Math.max(16, Math.min(1600, Math.round(48 * w / h))), g = canvas(W, 48); g.fillStyle = '#808080'; g.fillRect(0, 0, W, 48)
  g.scale(W / w, 48 / h); g.translate(w / 2, h / 2); g.rotate(-turn); g.translate(-x, -y); g.drawImage(img, 0, 0)
  const o = (await m.read.run({ [m.read.inputNames[0]]: planes(g, W, 48, [.5, .5, .5], [.5, .5, .5], Math.max(W, 160)) }))[m.read.outputNames[0]], [, steps, n] = o.dims, p = o.data; let text = '', sure = 0, k = 0, last = 0
  for (let t = 0; t < steps; t++) { let best = 0, v = -1; for (let i = t * n, j = 0; j < n; j++, i++) if (p[i] > v) { v = p[i]; best = j } if (best && best !== last) { text += m.letters[best] ?? ''; sure += v; k++ } last = best }
  return { text: text.trim(), sure: k ? sure / k : 0, x, y, w, h }
}
async function read(img, tell) {
  const m = await load(); tell('reading'); const f = Math.min(1, SIDE / Math.max(img.width, img.height)), W = Math.max(32, Math.round(img.width * f / 32) * 32), H = Math.max(32, Math.round(img.height * f / 32) * 32), g = canvas(W, H); g.drawImage(img, 0, 0, W, H)
  const map = (await m.find.run({ [m.find.inputNames[0]]: planes(g, W, H, [.485, .456, .406], [.229, .224, .225]) }))[m.find.outputNames[0]].data, kx = img.width / W, ky = img.height / H
  const boxes = patches(map, W, H).sort((a, b) => b.n - a.n).slice(0, MOST).map(b => ({ ...b, x: b.x * kx, y: b.y * ky, w: b.w * kx, h: b.h * ky })), out = []
  for (const b of boxes) { const l = await line(m, img, b); if (l.text && l.sure > .5) out.push(l) }
  return { lines: out.sort((a, b) => a.y - b.y), width: img.width, height: img.height }
}
// The page sends {id, img}, an ImageBitmap, and gets {id, stage} while it waits, then {id, lines} or {id, error}.
onmessage = async ({ data: { id, img } }) => { try { postMessage({ id, ...await read(img, stage => postMessage({ id, stage })) }) } catch (e) { postMessage({ id, error: String(e?.message || e) }) } finally { img.close() } }
