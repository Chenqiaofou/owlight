// Runs in an empty page next to the app. It gets pictures of the app and measures what can really be seen.
(() => {
const E = window.eye = {}, lin = Float64Array.from({length: 256}, (_, v) => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4);
const lum = (r, g, b) => .2126 * lin[r] + .7152 * lin[g] + .0722 * lin[b], ratio = (a, b) => a > b ? (a + .05) / (b + .05) : (b + .05) / (a + .05);
const pics = {};
E.load = async named => { await Promise.all(Object.entries(named).map(async ([k, b64]) => {
  const bytes = Uint8Array.from(atob(b64), c => c.charCodeAt(0)), bmp = await createImageBitmap(new Blob([bytes], {type: 'image/png'}));
  const c = new OffscreenCanvas(bmp.width, bmp.height).getContext('2d', {willReadFrequently: true}); c.drawImage(bmp, 0, 0);
  const d = c.getImageData(0, 0, bmp.width, bmp.height); pics[k] = {w: bmp.width, h: bmp.height, d: d.data, l: null}; bmp.close(); })); return 1; };
const L = p => { if (p.l) return p.l; const l = p.l = new Float32Array(p.w * p.h), d = p.d; for (let i = 0, j = 0; i < l.length; i++, j += 4) l[i] = lum(d[j], d[j + 1], d[j + 2]); return l; };
const at = (list, q) => list.length ? list[Math.min(list.length - 1, Math.floor(list.length * q))] : 0;
const r2 = v => Math.round(v * 100) / 100;
const px = (r, p) => [Math.max(0, Math.floor(r[0])), Math.max(0, Math.floor(r[1])), Math.min(p.w, Math.ceil(r[0] + r[2])), Math.min(p.h, Math.ceil(r[1] + r[3]))];
// The most frequent colour, in steps of 8.
function most(list) { const n = new Map(); let best = null, top = 0; for (const c of list) { const k = c[0] >> 3 << 10 | c[1] >> 3 << 5 | c[2] >> 3, v = (n.get(k) || 0) + 1; n.set(k, v); if (v > top) { top = v; best = c; } } return best; }

function text(t) {
  const A = pics.all, B = pics.words, al = L(A), bl = L(B), cs = [], back = [], strong = [], f = t.colour[3] * t.opacity;
  let total = 0, changed = 0;
  for (const r of t.rects) { const [x0, y0, x1, y1] = px(r, A);
    for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = y * A.w + x, j = i * 4; total++;
      const d = Math.abs(A.d[j] - B.d[j]) + Math.abs(A.d[j + 1] - B.d[j + 1]) + Math.abs(A.d[j + 2] - B.d[j + 2]);
      if (d > 6) { changed++; strong.push([d, i]); } } }
  const few = changed < Math.max(4, total * .004);
  strong.sort((a, b) => b[0] - a[0]);
  const near = few ? null : strong.slice(0, Math.max(4, strong.length * .6 | 0));
  const one = (i, j) => { const bg = [B.d[j], B.d[j + 1], B.d[j + 2]]; back.push(bg); let c; if (t.measured) c = ratio(al[i], bl[i]); else { const fg = [0, 1, 2].map(k => Math.round(t.colour[k] * f + bg[k] * (1 - f))); c = ratio(lum(...fg), bl[i]); } cs.push(c); };
  if (few) for (const r of t.rects) { const [x0, y0, x1, y1] = px(r, A); for (let y = y0; y < y1; y += 2) for (let x = x0; x < x1; x += 2) one(y * A.w + x, (y * A.w + x) * 4); }
  else for (const [, i] of t.measured ? near.slice(0, Math.max(4, near.length * .25 | 0)) : near) one(i, i * 4);
  const bg = most(back) || [0, 0, 0], ls = back.map(c => lum(...c)).sort((a, b) => a - b);
  cs.sort((a, b) => a - b);
  const mid = at(cs, .5);
  let fg = [0, 1, 2].map(k => Math.round(t.colour[k] * f + bg[k] * (1 - f)));
  if (t.measured && !few) { const i = strong[0][1] * 4; fg = [A.d[i], A.d[i + 1], A.d[i + 2]]; }
  return {c: r2(mid), lo: r2(at(cs, .15)), bg, fg, varied: ratio(at(ls, .9), at(ls, .1)) > 1.6, covered: few && !t.measured && mid > 1.35 && total > 60, share: r2(changed / Math.max(1, total))};
}
// A picture or an icon as a small grid: how much each cell stands out from what is behind it.
function grid(t) {
  const A = pics.all, C = pics.none, al = L(A), cl = L(C), [x0, y0, x1, y1] = px(t.rects[0], A), w = x1 - x0, h = y1 - y0;
  const nx = Math.min(24, Math.max(4, Math.round(w / 3))), ny = Math.min(24, Math.max(4, Math.round(h / 3))), cells = new Array(nx * ny).fill(1), light = new Array(nx * ny).fill(0), ink = [], cs = [];
  for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = y * A.w + x, j = i * 4, k = Math.min(ny - 1, ((y - y0) * ny / h) | 0) * nx + Math.min(nx - 1, ((x - x0) * nx / w) | 0);
    const far = Math.abs(A.d[j] - C.d[j]) + Math.abs(A.d[j + 1] - C.d[j + 1]) + Math.abs(A.d[j + 2] - C.d[j + 2]), c = far < 9 ? 1 : Math.max(ratio(al[i], cl[i]), 1 + far / 220);  // a red on a grey of the same brightness can still be seen
    if (c > cells[k]) cells[k] = c; light[k] += al[i]; if (c > 1.08) { cs.push(c); if (ink.length < 6000) ink.push([A.d[j], A.d[j + 1], A.d[j + 2]]); } }
  cs.sort((a, b) => a - b);
  const n = w * h / (nx * ny), back = []; for (let y = y0; y < y1; y += 3) for (let x = x0; x < x1; x += 3) { const j = (y * A.w + x) * 4; back.push([C.d[j], C.d[j + 1], C.d[j + 2]]); }
  return {top: r2(Math.max(at(cs, .92), cs.length > w * h * .6 ? [...cells].sort((a, b) => b - a)[2] || 1 : 1)), mid: r2(at(cs, .5)), ink: r2(cs.length / Math.max(1, w * h)), colour: most(ink), bg: most(back), nx, ny, cells: cells.map(r2), light: light.map(v => r2(v / n))};
}
// Along each side of a box: is there anything that shows where it ends?
function edges(t) {
  const C = pics.none, cl = L(C), [x, y, w, h] = t.whole, out = [];
  const near = [], pixel = (X, Y) => { const j = (Y * C.w + X) * 4; return [C.d[j], C.d[j + 1], C.d[j + 2]]; };
  const go = (px, py, dx, dy) => { let lo = 9, hi = 0, inn = null, outer = null; for (let k = -7; k <= 5; k++) { const X = Math.floor(px + dx * k), Y = Math.floor(py + dy * k); if (X < 0 || Y < 0 || X >= C.w || Y >= C.h) continue; const v = cl[Y * C.w + X]; lo = Math.min(lo, v); hi = Math.max(hi, v); if (k === 5) inn = pixel(X, Y); if (k === -7) outer = pixel(X, Y); } return lo > 1 ? null : [ratio(hi, lo), outer, inn]; };
  const inset = Math.min(t.radius + 3, w / 4, h / 4);
  for (const [s, on] of [[0, y > 1], [1, x + w < C.w - 1], [2, y + h < C.h - 1], [3, x > 1]]) { if (!on) { out.push(null); near.push(null); continue; }
    const got = []; for (const q of [.2, .35, .5, .65, .8]) { const p = s % 2 ? y + inset + (h - 2 * inset) * q : x + inset + (w - 2 * inset) * q; const v = s === 0 ? go(p, y, 0, 1) : s === 2 ? go(p, y + h - 1, 0, -1) : s === 3 ? go(x, p, 1, 0) : go(x + w - 1, p, -1, 0); if (v) got.push(v); }
    got.sort((a, b) => a[0] - b[0]); const mid = got.length > 2 ? got[got.length >> 1] : null; out.push(mid && r2(mid[0])); near.push(mid && mid[1] && mid[2] ? [mid[1], mid[2]] : null); }  // near: what lies on both sides of the edge
  const [x0, y0, x1, y1] = px(t.rects[0], C), some = []; const sx = Math.max(1, (x1 - x0) / 16 | 0), sy = Math.max(1, (y1 - y0) / 12 | 0);
  for (let Y = y0 + (sy >> 1); Y < y1; Y += sy) for (let X = x0 + (sx >> 1); X < x1; X += sx) { const j = (Y * C.w + X) * 4; some.push([C.d[j], C.d[j + 1], C.d[j + 2]]); }
  const fill = most(some) || [0, 0, 0];
  return {edge: out, near, fill, share: r2(some.filter(c => Math.abs(c[0] - fill[0]) + Math.abs(c[1] - fill[1]) + Math.abs(c[2] - fill[2]) < 24).length / Math.max(1, some.length))};
}
E.measure = items => items.map(t => t.kind === 'text' || t.glyph ? text(t) : t.kind === 'box' ? edges(t) : grid(t));
E.page = name => { const p = pics[name], l = Array.from(L(p).filter((_, i) => i % 37 === 0)).sort((a, b) => a - b), some = []; for (let i = 0; i < p.d.length; i += 4 * 97) some.push([p.d[i], p.d[i + 1], p.d[i + 2]]); return {mid: r2(at(l, .5)), dark: r2(l.filter(v => v < .2).length / l.length), light: r2(l.filter(v => v > .6).length / l.length), colour: most(some)}; };
// How much changes around a box between two pictures?
E.change = (a, b, rects) => { const A = pics[a], B = pics[b], al = L(A), bl = L(B); return rects.map(r => { const [x0, y0, x1, y1] = px([r[0] - 6, r[1] - 6, r[2] + 12, r[3] + 12], A); let n = 0; const cs = []; for (let y = y0; y < y1; y++) for (let x = x0; x < x1; x++) { const i = y * A.w + x, c = ratio(al[i], bl[i]); if (c > 1.06) { n++; cs.push(c); } } cs.sort((p, q) => p - q); return {n, top: r2(at(cs, .85)), needs: Math.round(2 * (r[2] + r[3]))}; }); };
E.differ = (a, b) => { const A = pics[a], B = pics[b], h = Math.min(A.h, B.h), w = Math.min(A.w, B.w); let n = 0; for (let y = 0; y < h; y++) for (let x = 0; x < w; x++) { const i = (y * A.w + x) * 4, j = (y * B.w + x) * 4; if (Math.abs(A.d[i] - B.d[j]) + Math.abs(A.d[i + 1] - B.d[j + 1]) + Math.abs(A.d[i + 2] - B.d[j + 2]) > 24) n++; } return (n + Math.abs(A.h - B.h) * w) / Math.max(1, Math.max(A.h, B.h) * w); };
})();
