// Runs inside the page that is looked at. It reads and never changes what the app does.
(() => {
if (window.__owl) return;
const O = {els: [], was: null}, ids = new WeakMap(), colours = new Map();
Object.defineProperty(window, '__owl', {value: O, enumerable: false, configurable: true});
const cx = Object.assign(document.createElement('canvas'), {width: 1, height: 1}).getContext('2d', {willReadFrequently: true});
const css = (el, p) => getComputedStyle(el, p);
const W = () => innerWidth, H = () => innerHeight;

// Any CSS colour as [r, g, b, a].
function rgba(s) {
  if (!s) return [0, 0, 0, 0];
  let v = colours.get(s);
  if (v) return v;
  const m = /^rgba?\(([\d.]+), ([\d.]+), ([\d.]+)(?:, ([\d.]+))?\)$/.exec(s);
  if (m) v = [+m[1], +m[2], +m[3], m[4] === undefined ? 1 : +m[4]];
  else { cx.clearRect(0, 0, 1, 1); cx.fillStyle = '#000'; cx.fillStyle = s; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; v = [d[0], d[1], d[2], Math.round(d[3] / 2.55) / 100]; }
  colours.set(s, v);
  return v;
}
const id = el => { if (!ids.has(el)) { ids.set(el, O.els.length); O.els.push(el); } return ids.get(el); };
const up = el => el.assignedSlot || el.parentElement || (el.getRootNode() instanceof ShadowRoot ? el.getRootNode().host : null);
const kids = el => el.shadowRoot ? [...el.shadowRoot.children, ...el.children] : [...el.children];
const SKIP = new Set(['SCRIPT', 'STYLE', 'NOSCRIPT', 'TEMPLATE', 'HEAD', 'META', 'LINK', 'TITLE', 'VITE-ERROR-OVERLAY', 'NEXTJS-PORTAL', 'OPTION', 'OPTGROUP', 'DATALIST', 'AREA', 'MAP', 'PARAM', 'SOURCE', 'TRACK']);
function* walk(el) { if (SKIP.has(el.tagName)) return; yield el; if (el.tagName === 'IFRAME' || el.tagName === 'OBJECT') return; for (const k of kids(el)) yield* walk(k); }
function path(el) { const out = []; for (let e = el; e && e !== document.documentElement; e = up(e)) { const p = e.parentNode; out.unshift(p ? [...p.children].indexOf(e) : 0); } return out.join('/'); }
const words = s => (s || '').replace(/\s+/g, ' ').trim();
const cls = el => words(typeof el.className === 'string' ? el.className : el.getAttribute('class') || '');
const own = el => [...el.childNodes].filter(n => n.nodeType === 3 && n.data.trim());

// The name a person would use for this element.
function name(el) {
  const c = cls(el).split(' ').filter(x => x && !/^(css|sc|svelte|jsx|astro)-|[:[\]/]|^_|^\d|^owl/.test(x)).slice(0, 2).join('.');
  return el.localName + (el.id && !/\d{3}|:/.test(el.id) ? '#' + el.id : c ? '.' + c : '');
}
function says(el) { if (el.localName === 'svg' || el.localName === 'canvas') return words(el.getAttribute('aria-label') || (el.querySelector(':scope > title') || {}).textContent || '').slice(0, 60); return words(el.getAttribute('aria-label') || (el.innerText === undefined ? el.textContent : el.innerText) || el.getAttribute('title') || el.getAttribute('alt') || el.getAttribute('placeholder') || '').slice(0, 60); }

const OFF = ':disabled,[aria-disabled="true"],[data-disabled]:not([data-disabled="false"]),[inert],.disabled,.is-disabled';
function off(el) {
  for (let e = el; e; e = up(e)) if (e.matches(OFF)) return true;
  const l = el.closest('label');
  return !!(l && l.control && l.control.matches(OFF));
}
function hidden(el) { for (let e = el; e; e = up(e)) if (e.getAttribute('aria-hidden') === 'true') return true; return false; }
function chain(el) {  // how see-through it is, and whether a filter changes its colours
  let o = 1, odd = false;
  for (let e = el; e; e = up(e)) { const s = css(e); o *= +s.opacity; if (s.filter !== 'none' || s.mixBlendMode !== 'normal') odd = true; }
  return [o, odd];
}
const cut = r => { const x = Math.max(0, r.left), y = Math.max(0, r.top), q = Math.min(W(), r.right), b = Math.min(H(), r.bottom); return [x, y, q - x, b - y]; };
const big = (r, w = 3, h = 3) => r[2] >= w && r[3] >= h;
const round = r => r.map(v => Math.round(v * 10) / 10);
const inside = (a, b) => { for (let e = b; e; e = up(e)) if (e === a) return true; return false; };
const PICTURE = new Set(['IMG', 'CANVAS', 'VIDEO', 'IFRAME', 'OBJECT', 'EMBED']);
function solid(el) { const s = css(el); return PICTURE.has(el.tagName) || rgba(s.backgroundColor)[3] > .9 && +s.opacity > .9; }
function stack(el, x, y) { const r = el.getRootNode(); return (r.elementsFromPoint ? r : document).elementsFromPoint(Math.min(W() - 1, Math.max(0, x)), Math.min(H() - 1, Math.max(0, y))); }

// Can this point of the element be seen, or is something in front of it? Returns what lies behind the element there.
function behind(el, x, y) {
  const all = stack(el, x, y);
  let at = all.indexOf(el);
  if (at < 0) { const p = up(el); if (el.localName !== 'svg' && !(el instanceof SVGElement)) return null; at = all.findIndex(e => e === p || inside(e, el) || inside(el, e)); if (at < 0) return null; }
  for (const e of all.slice(0, at)) if (!inside(el, e) && !inside(e, el) && solid(e)) return null;
  return all.slice(at);
}
// The element that paints what is behind a text.
function ground(list) {
  for (const e of list || []) {
    const s = css(e), c = rgba(s.backgroundColor);
    if (PICTURE.has(e.tagName) || s.backgroundImage !== 'none' && !s.webkitBackgroundClip.includes('text')) return {id: id(e), picture: true, colour: c, name: name(e)};
    if (c[3] > .5) return {id: id(e), colour: c, name: name(e), key: path(e)};
  }
  return {id: id(document.documentElement), colour: rgba('Canvas'), name: 'the page', page: true, key: ''};
}
// The plain colour behind an element, worked out from the CSS. null if there is a picture or a gradient.
function under(el) {
  const list = [];
  for (let e = el; e; e = up(e)) { const s = css(e), c = rgba(s.backgroundColor); if (s.backgroundImage !== 'none') return null; if (c[3]) list.push(c); if (c[3] >= .99) break; }
  let out = canvas();
  for (const c of list.reverse()) out = [0, 1, 2].map(i => c[i] * c[3] + out[i] * (1 - c[3]));
  return out;
}
function canvas() {  // what the browser itself paints: white, or nearly black if the page says it can be dark
  const e = document.createElement('owl-probe');
  e.style.cssText = 'all:initial;color-scheme:inherit;background:Canvas;display:none';
  document.documentElement.append(e);
  const c = rgba(css(e).backgroundColor);
  e.remove();
  return c.slice(0, 3);
}
const base = el => ({id: id(el), key: path(el), tag: el.localName, name: name(el), cls: cls(el).slice(0, 400), says: says(el)});
const SMALL = 72;

// chosen, focused or marked as wrong: such a frame has to be seen
const meant = el => el.matches(':focus,:checked,[aria-selected=true],[aria-checked=true],[aria-pressed=true],[aria-invalid=true],[aria-current]:not([aria-current=false]),[data-state=active],[data-state=checked],[data-state=on]') || /(^|[\s_-])(active|selected|current|checked|focus(ed)?|error|invalid|danger|warning|alert)([\s_-]|$)/i.test(cls(el));
// a frame around a picture
const framed = (el, box) => [...el.querySelectorAll('img,video,canvas,picture,iframe')].slice(0, 3).some(p => { const b = p.getBoundingClientRect(); return b.width * b.height > box.width * box.height * .7; });
O.collect = roots => {
  const out = [], tidy = [];
  const mark = (el, v) => { el.setAttribute('data-owl', v); tidy.push(el); };
  const list = roots ? roots.map(i => O.els[i]).filter(e => e && e.isConnected).flatMap(e => [...walk(e)]) : [...walk(document.body)];
  for (const el of new Set(list)) {
    if (el.checkVisibility && !el.checkVisibility({visibilityProperty: true})) continue;
    const s = css(el), svg = el instanceof SVGElement, box = el.getBoundingClientRect(), r = cut(box);
    if (el.localName === 'svg' && el.ownerSVGElement) continue;
    // ---- words
    const field = (el.localName === 'input' && !/^(checkbox|radio|range|color|file|hidden|image)$/.test(el.type)) || el.localName === 'textarea' || el.localName === 'select';
    const nodes = field ? [] : own(el);
    if (nodes.length || field && big(r)) {
      let rects, text, colour, hint = false;
      if (field) {
        hint = !el.value && !!el.placeholder && el.localName !== 'select';
        text = el.localName === 'select' ? words(el.selectedOptions[0] && el.selectedOptions[0].text) : words(el.value || (hint ? el.placeholder : ''));
        const p = side => parseFloat(s['padding' + side]) + parseFloat(s['border' + side + 'Width']), tall = parseFloat(s.fontSize) * 1.3;
        const left = box.left + p('Left'), top = el.localName === 'textarea' ? box.top + p('Top') : (box.top + box.bottom - tall) / 2;
        const wide = Math.min(box.right - p('Right') - left, text.length * parseFloat(s.fontSize) * .62 + 6);
        const x = s.textAlign === 'center' ? (box.left + box.right - wide) / 2 : left;
        rects = [{left: x, top, right: x + wide, bottom: top + tall}];
        colour = hint ? css(el, '::placeholder').color : s.webkitTextFillColor;
      } else {
        text = words(nodes.map(n => n.data).join(' '));
        const g = document.createRange();
        rects = nodes.slice(0, 6).flatMap(n => { g.selectNodeContents(n); return [...g.getClientRects()]; });
        colour = svg ? (s.fill === 'none' ? s.stroke : s.fill) : s.webkitTextFillColor;
      }
      const seen = rects.map(cut).filter(q => big(q)).slice(0, 5);
      const letters = /[\p{L}\p{N}]/u.test(text), glyph = /[\uE000-\uF8FF]|[\u{F0000}-\u{FFFFD}]/u.test(text), emoji = /\p{Extended_Pictographic}/u.test(text) && !letters && !/[★☆✓✔✕✖✗✘☰→←↑↓▶◀●○■]/.test(text);
      if (text && seen.length && !emoji && parseFloat(s.fontSize) >= 5) {
        let where = null;
        const shown = seen.filter(q => { const b = behind(el, q[0] + q[2] / 2, q[1] + q[3] / 2); if (b && !where) where = b; return b; });
        const [o, odd] = chain(el);
        if (shown.length && o > .04) {
          const clip = (s.webkitBackgroundClip || '').includes('text'), paint = /url\(/.test(colour);
          if (clip) mark(el, 'g');
          out.push({...base(el), kind: letters && !glyph ? 'text' : 'icon', glyph: !letters || glyph, says: text.slice(0, 60), rects: shown.map(round), size: parseFloat(s.fontSize) * (svg ? box.height / Math.max(1, el.getBBox().height) || 1 : 1), bold: +s.fontWeight >= 700,
            colour: rgba(colour), measured: clip || odd || paint, opacity: o, hint, off: off(el), quiet: hidden(el), on: ground(field ? where : where.filter(e => e !== el || rgba(s.backgroundColor)[3] > .5)), prop: svg ? 'fill' : 'color', chart: svg, drawing: svg && el.ownerSVGElement ? path(el.ownerSVGElement) : '', struck: /line-through/.test(s.textDecorationLine), logo: /logo|brand/i.test(cls(el) + el.id)});
        }
      }
    }
    if (svg && el.localName !== 'svg') continue;
    // ---- pictures and icons
    const mask = (s.maskImage || s.webkitMaskImage || 'none') !== 'none', image = /url\(|image-set/.test(s.backgroundImage);
    const pseudo = ['::before', '::after'].some(p => { const q = css(el, p); return q.content && !/^(none|normal|""|'')$/.test(q.content) && q.display !== 'none'; });
    const empty = !own(el).length && !el.children.length;
    const small = r[2] <= SMALL && r[3] <= SMALL;
    let kind = null;
    if (el.localName === 'svg' || el.localName === 'img') kind = small || el.localName === 'svg' && r[3] <= 40 ? 'icon' : 'picture';
    else if (el.localName === 'canvas') kind = 'canvas';
    else if (el.localName === 'iframe') kind = 'embed';
    else if (empty && small && (mask || image)) { kind = 'icon'; mark(el, 'i'); }
    else if (empty && small && pseudo && !field) kind = 'icon';
    if (kind && big(r, 5, 5)) {
      const [o] = chain(el), where = behind(el, r[0] + r[2] / 2, r[1] + r[3] / 2);
      if (o > .04 && where) out.push({...base(el), kind, partly: r[3] < box.height - 2 && box.height < H() * .9 || r[2] < box.width - 2, rects: [round(r)], opacity: o, off: off(el), quiet: hidden(el) && !el.closest('a,button,[role=button],label,summary,li,td'), on: ground(where.filter(e => e !== el)), src: el.currentSrc || el.src || '',
        prop: el.localName === 'svg' ? 'fill' : mask ? 'background-color' : pseudo ? 'color' : image ? 'background-image' : '', svg: el.localName === 'svg', logo: /logo|brand/i.test(cls(el) + el.id + (el.alt || '') + (el.src || '').slice(-80)), qr: /\bqr/i.test(cls(el) + el.id + (el.alt || '') + (el.src || '').slice(-80)), solid: O.solids && O.solids.get(el), text: el.localName === 'svg' && !!el.querySelector('text')});
    }
    // ---- edges and blocks
    const upright = r[2] > 0 && r[2] <= 3 && r[3] >= 16;  // a line between two columns
    if (svg || el.localName === 'img' || !big(r, 20, 1) && !upright) continue;
    const sides = ['Top', 'Right', 'Bottom', 'Left'].map(d => parseFloat(s['border' + d + 'Width']) > 0 && !/none|hidden/.test(s['border' + d + 'Style']) && rgba(s['border' + d + 'Color'])[3] > .02 ? rgba(s['border' + d + 'Color']) : null);
    const bg = rgba(s.backgroundColor), shadow = s.boxShadow !== 'none' && !/^rgba\(0, 0, 0, 0\)( 0px)+( \w+)?(, rgba\(0, 0, 0, 0\)( 0px)+( \w+)?)*$/.test(s.boxShadow), line = (r[3] <= 3 || upright) && bg[3] > .02;
    // `0 0 0 1px` is a border that is written as a shadow
    const ring = shadow && s.boxShadow.split(/,(?![^(]*\))/).map(x => /^\s*(.+\)) 0px 0px 0px (\d+(?:\.\d+)?)px( inset)?\s*$/.exec(x)).filter(m => m && +m[2] > .4 && +m[2] <= 3).map(m => rgba(m[1])).find(x => x[3] > .05) || null;
    if (upright && !line) continue;
    if (!sides.some(Boolean) && !shadow && bg[3] < .05 && s.backgroundImage === 'none') continue;
    if (el === document.body) continue;
    const [o] = chain(el);
    if (o < .05) continue;
    const mid = behind(el, r[0] + r[2] / 2, r[1] + r[3] / 2), corner = behind(el, r[0] + Math.min(4, r[2] / 2), r[1] + r[3] / 2);
    if (!mid && !corner) continue;
    const control = field || el.localName === 'input';
    out.push({...base(el), kind: 'box', rects: [round(r)], whole: round([box.left, box.top, box.width, box.height]), sides, shadow: shadow ? s.boxShadow : '', bg, gradient: s.backgroundImage !== 'none', radius: parseFloat(s.borderTopLeftRadius) || 0, line, upright, ring, ink: rgba(s.color), meant: meant(el), frame: framed(el, box),
      role: control ? 'field' : el.matches('button,a,[role=button],[role=switch],[role=slider],[role=progressbar],[role=checkbox],[role=radio],progress,meter,summary,[role=tab]') ? 'button' : el.matches('pre,code,[class*=language-],[class*=highlight],.hljs,[class*=code]') ? 'code' : line ? 'line' : 'block', type: el.type || '',
      off: off(el), quiet: false, opacity: o, floats: /fixed|absolute/.test(s.position), part: el.matches('[role=switch],[role=slider],[role=progressbar],progress,meter,[class*=toggle i],[class*=switch i],[class*=thumb i],[class*=knob i]') || !!(el.parentElement && el.parentElement.closest('button,[role=button],[role=switch],[role=slider],[role=progressbar],progress,meter')), native: control && s.appearance !== 'none' && !/^(text|search|email|password|url|tel|number)$/.test(el.type) });
  }
  O.tidy = tidy;
  return out;
};

// Three pictures are compared: everything, without the words, without the words and the pictures.
const sheet = new CSSStyleSheet(), still = new CSSStyleSheet();
still.replaceSync('*,*::before,*::after{transition:none!important;caret-color:transparent!important;scroll-behavior:auto!important;pointer-events:auto!important}');
const HIDE = {
  words: '*,*::before,*::after,*::placeholder,*::marker{-webkit-text-fill-color:transparent!important;text-decoration-color:transparent!important;-webkit-text-stroke-color:transparent!important}svg text,svg tspan,svg textPath{fill:transparent!important;stroke:transparent!important}[data-owl="g"]{background-image:none!important}*::marker{color:transparent!important}',
  pictures: 'svg,svg *,img,canvas,iframe,[data-owl="i"]{visibility:hidden!important}'};
HIDE.all = HIDE.words + HIDE.pictures;
function roots() { const out = [document]; for (const e of walk(document.documentElement)) if (e.shadowRoot) out.push(e.shadowRoot); return out; }
function put(on) { for (const r of roots()) { const rest = [...r.adoptedStyleSheets].filter(s => s !== sheet && s !== still); r.adoptedStyleSheets = on ? [...rest, still, sheet] : rest; } }
const frame = () => new Promise(r => { const t = setTimeout(r, 120); requestAnimationFrame(() => requestAnimationFrame(() => { clearTimeout(t); r(1); })); });
O.hide = async what => { sheet.replaceSync(HIDE[what] || ''); put(true); await frame(); return 1; };
O.calm = async () => {
  sheet.replaceSync(''); put(true);
  for (const a of document.getAnimations()) try { a.effect.getComputedTiming().endTime === Infinity ? a.pause() : a.finish(); } catch (e) {}
  if (!O.solids) {  // which pictures are see-through?
    O.solids = new Map();
    for (const i of document.images) try { if (!i.naturalWidth) continue; const c = Object.assign(document.createElement('canvas'), {width: 24, height: 24}).getContext('2d'); c.drawImage(i, 0, 0, 24, 24); const d = c.getImageData(0, 0, 24, 24).data; let n = 0; for (let p = 3; p < d.length; p += 4) if (d[p] < 200) n++; O.solids.set(i, n < 12); } catch (e) {}
  }
  await frame();
  return 1;
};
O.free = () => { put(false); for (const e of document.querySelectorAll('[data-owl]')) e.removeAttribute('data-owl'); for (const e of O.tidy || []) e.removeAttribute('data-owl'); return 1; };

// ---- scrolling: the page itself, and every large part that scrolls on its own
O.scrollers = () => {
  const root = document.scrollingElement || document.documentElement, out = [];
  if (root.scrollHeight > H() + 40) out.push({id: id(root), page: true, tall: root.scrollHeight, view: H()});
  for (const e of walk(document.body)) { if (e === root || e === document.body) continue; if (e.scrollHeight > e.clientHeight + 40 && e.clientHeight > 180 && e.clientWidth > 200 && /auto|scroll/.test(css(e).overflowY)) out.push({id: id(e), tall: e.scrollHeight, view: e.clientHeight, big: e.clientWidth * e.clientHeight > W() * H() * .4, name: name(e)}); }
  return out.slice(0, 4);
};
O.centre = async i => { const e = O.els[i]; if (!e || !e.isConnected) return null; e.scrollIntoView({block: 'center', inline: 'center', behavior: 'instant'}); await frame(); return [scrollX, scrollY]; };
O.scroll = async (i, y) => { const e = O.els[i]; if (e) e.scrollTo({top: y, behavior: 'instant'}); await frame(); return e ? e.scrollTop : 0; };

// ---- what the theme is made of
const NAMES = /^(:root|html|body|:host|\.dark|\.light|\[data-[\w-]+[^\]]*\]|[\w.#[\]="'-]*(theme|dark|light)[\w.#[\]="'-]*)/i;
function* rules(list, depth = 0) { if (depth > 8) return; for (const r of list || []) { yield r; if (r.cssRules && r.cssRules.length) yield* rules(r.cssRules, depth + 1); } }
function* everyRule() { for (const s of [...document.styleSheets, ...document.adoptedStyleSheets]) { if (s === sheet || s === still) continue; let l; try { l = s.cssRules; } catch (e) { continue; } yield* rules(l); } }
// The whole selector of a rule, also when it is written inside another one.
function whole(r) {
  const s = r.selectorText || '', p = r.parentRule;
  let up = p; while (up && !up.selectorText) up = up.parentRule;
  if (!s) return up ? whole(up) : '';
  return up ? s.split(/,(?![^(]*\))/).map(x => x.includes('&') ? x.replace(/&/g, whole(up)) : whole(up) + ' ' + x.trim()).join(',') : s;
}
O.theme = () => {
  const marks = new Map(), vars = new Set();
  let dark = 0, forced = 0, selection = false, count = 0;
  for (const r of everyRule()) {
    count++;
    if (r instanceof CSSMediaRule && /prefers-color-scheme:\s*dark/.test(r.conditionText)) dark += r.cssRules.length || 1;
    const sel = whole(r);
    if (!sel) continue;
    if (/::selection/.test(sel)) selection = true;
    for (const m of sel.matchAll(/(html|body|:root)?(\.(?:dark(?:-?(?:mode|theme))?|theme-?dark|night(?:-?mode)?)(?![\w-])|\[data-[\w-]+[~|^$*]?=["']?(?:dark|night)["']?\]|\[(?:theme|color-scheme|class)[~|^$*]?=["']?dark["']?\])/gi)) { const k = (m[1] === 'body' ? 'body' : 'html') + m[2].replace(/["']/g, '').replace(/[~|^$*]=/, '='); marks.set(k, (marks.get(k) || 0) + 1); }
    if (r.style && NAMES.test(sel)) for (const p of r.style) if (p.startsWith('--')) vars.add(p);
  }
  const c = {}, h = css(document.documentElement), b = css(document.body);
  for (const v of vars) {
    let t = (b.getPropertyValue(v) || h.getPropertyValue(v)).trim();
    if (/^[\d.]+(deg)?[ ,]+[\d.]+%[ ,]+[\d.]+%(\s*\/.*)?$/.test(t)) t = 'hsl(' + t + ')';
    if (t && t.length < 90 && !/^[\d.]+$/.test(t) && CSS.supports('color', t)) c[v] = rgba(t);
  }
  const at = e => Object.fromEntries([...e.attributes].filter(a => a.name === 'class' || a.name === 'style' || a.name.startsWith('data-') && a.name !== 'data-owl' || /theme|scheme|mode/.test(a.name)).map(a => [a.name, a.value]));
  let saved = {}; try { saved = Object.fromEntries(Object.entries(localStorage).filter(([k, v]) => v.length < 400)); } catch (e) {}
  return {marks: [...marks].sort((a, b) => b[1] - a[1]).map(m => m[0]).slice(0, 6), media: dark, selection, rules: count, vars: c, html: at(document.documentElement), body: at(document.body), saved, canvas: canvas(), scheme: h.colorScheme, meta: (document.querySelector('meta[name="color-scheme"]') || {}).content || '',
    title: document.title, native: [...new Set([...document.querySelectorAll('input,select,textarea')].filter(e => e.offsetWidth).map(e => e.localName === 'input' ? e.type : e.localName))], password: !!document.querySelector('input[type=password]'), fields: document.querySelectorAll('input').length, words: words(document.body.innerText).length};
};
O.mark = m => { const [, on, k] = /^(html|body)(.+)$/.exec(m), e = on === 'body' ? document.body : document.documentElement; if (k[0] === '.') { e.classList.remove('light'); e.classList.add(k.slice(1)); } else { const [, a, v] = /\[([\w-]+)=([\w-]+)\]/.exec(k); e.setAttribute(a, v); } return 1; };

// ---- things that can be pressed
const DANGER = /\b(delete|remove|destroy|erase|clear|reset|discard|pay|buy|purchase|check ?out|place order|subscribe|donate|submit|send|publish|post|save|confirm|log ?out|sign ?out|log ?in|sign ?in|unsubscribe|deactivate|archive|install|upgrade|transfer|withdraw|download|print|approve|reject|block|ban|run|deploy|restart|logout|signout)\b|(?<!已|最近|被)(?:删除|移除)|清空|重置|支付|付款|购买|结算|下单|提交|发送|发布|保存|确认|退出|注销|登录|订阅|下载|打印|部署|停止/i;
const label = el => { const out = []; for (const s of [el.getAttribute('aria-label'), el.title, el.innerText, el.value && el.localName === 'input' && el.type !== 'checkbox' ? el.value : ''].map(s => words(s || ''))) if (s && !out.some(o => o.toLowerCase().includes(s.toLowerCase()))) out.push(s); return out.join(' ').slice(0, 80); };
const HARM = /\b(delete|remove|destroy|trash|garbage|pay|payment|buy|purchase|checkout|cart|submit|send|publish|log ?out|sign ?out|unsubscribe|paper plane|floppy|credit card|arrow right from bracket)\b|🗑|🚪/i;
const spoken = s => s.replace(/[-_:/.]/g, ' ').replace(/([a-z])([A-Z])/g, '$1 $2');
// `btn-dark` is only a black button, and `dark:bg-black` only a colour
const named = c => c.split(/\s+/).filter(c => !/(dark|light|theme):/.test(c) && !/^(dark|light|night|theme)$|(btn|button|bg|text|nav\w*|border|badge|link|outline|table|card|variant|color|colour|solid|ghost|is|has)[-_]+(outline[-_]+)?(dark|light|night|theme)/i.test(c)).join(' ');
const signs = el => spoken([...el.querySelectorAll('svg,i,img,use,span')].map(e => named(cls(e)) + ' ' + (e.getAttribute('data-icon') || '') + ' ' + (e.getAttribute('data-lucide') || '') + ' ' + (e.getAttribute('href') || '') + ' ' + (e.getAttribute('alt') || '')).join(' '));
// After this somebody is signed out, or something is gone. Whole words only: "Blog offers", "Design outline" and "Recently deleted" are pages like any other.
const entire = s => new RegExp('(?<![\\p{L}\\p{N}])(?:' + s + ')(?![\\p{L}\\p{N}])', 'iu'), MY = '(?:my |your |the |this )?';
const OUT = entire('(?:log|sign)(?: me| you)? ?(?:out|off)|end ' + MY + 'session|sessions? (?:end|destroy|delete)|abmelden|ausloggen|uitloggen|d[ée]connecter|d[ée]connexion|cerrar sesi[óo]n|выйти');
const GONE = entire('delete|remove|destroy|erase|unsubscribe|deactivate|revoke|disconnect|terminate|(?:cancel|end|stop) ' + MY + '(?:subscription|plan|membership|trial|renewal|account|order|booking|reservation)|(?:close|disable) ' + MY + 'account|(?:empty|clear) ' + MY + '(?:cart|basket|bag|trash|bin|history)|leave ' + MY + '(?:team|group|organi[sz]ation|workspace|project|server|channel)');
const GONE_CJK = /退出|登出|注销|註銷|(?<!已|最近|被)(删除|刪除|移除)|取消(订阅|訂閱|会员|续订|续费|自动续费|套餐|订单|预约|预订|绑定|关注)|退订|停用(?!词)|(关闭|禁用)(账|帐)|解除绑定|解绑|清空|结束会话|断开连接|退群|ログアウト|サインアウト|로그아웃/;
const ASKS = /^\W*(how|why|what|when|where|can)\b|如何|怎么|怎样|为什么|说明|指南|教程|协议|须知/i;  // a page about it
const leaves = s => !ASKS.test(s) && (OUT.test(spoken(s)) || GONE.test(spoken(s)) || GONE_CJK.test(s));
// not only by its words: on a phone they may be hidden, and only a bin is left
const risky = el => { const said = label(el), all = words(el.textContent || ''); return DANGER.test(said) || leaves(said) || all.length < 60 && (DANGER.test(all) || leaves(all)) || el.matches(asksFirst) || HARM.test(spoken([el.id, cls(el), el.getAttribute('name') || '', (el.getAttribute('onclick') || '').replace(/\.remove\w*\(/g, ''), el.getAttribute('formaction') || '', el.getAttribute('data-action') || ''].join(' ')) + ' ' + signs(el) + ' ' + (all.length < 60 ? spoken(all.replace(/_/g, ' ')) : '')); };
// The words of a switch for the theme. "Dark chocolate", a night bus and a new topic in a forum are not.
const DARK = /^\W*(dark|night|light)\W*$|\b(dark|night|light)[ _-]?(mode|theme|appearance|colou?rs?|style|version)\b|\b(switch|toggle|turn|go|use|enable|activate|change|make it)\b.{0,16}\b(dark|night|light)$|\b(light|dark|system|auto)\W+(light|dark|system|auto)\b|\b(appearance|colou?r.?(mode|scheme))\b|^\W*theme\b|\btheme\W*$|\btheme (toggle|switch|mode|settings)|^[^一-鿿\w]*(深色|暗色|夜间|暗黑|浅色|主题|外观)[^一-鿿\w]*$|(深色|暗色|夜间|暗黑|浅色)(模式|主题|外观)|(切换|开启|打开|使用|更换)(到|为|成)?(深色|暗色|夜间|暗黑|浅色|主题|外观)|主题(模式|切换|颜色|设置)|[🌙🌚🌓🌗☀🌞☾☽◐◑]/iu;
const SWITCH = /\b(dark|night|light) ?(mode|theme|switch|toggle|toggler)\b|\btheme (toggle|toggler|switch|switcher|changer|selector|picker|mode)\b|\b(toggle|switch|change|set) (the )?(theme|dark|night|mode|color)\b|\b(moon|sun)\b|\bcolor (mode|scheme)\b/i;
const press = 'button,[role=button],[role=switch],summary,input[type=checkbox],select,label,[role=combobox],[tabindex="0"],a:not([href]),a[href="#"],[onclick]';
const visible = el => { const r = el.getBoundingClientRect(); return r.width > 1 && r.height > 1 && el.checkVisibility({visibilityProperty: true}); };
O.toggles = (hidden = false, want = 'dark') => {  // hidden: also the ones in a menu that is closed now
  const other = want === 'dark' ? [/\b(light|day|sun)\b|浅色|日间|☀|🌞/i, /\b(dark(mode|theme)?|theme|moon|night|appearance|scheme)\b|深色|暗|夜|主题|外观|🌙|🌚|🌓|🌗|☾|☽|◐|◑/i] : [/\b(dark|night|moon)\b|深色|暗|夜|🌙|🌚|☾|☽/i, /\b(light|theme|sun|day|appearance|scheme)\b|浅色|日间|主题|外观|☀|🌞|🌓|🌗|◐|◑/i];
  const out = [];
  for (const el of document.querySelectorAll(press)) {
    const said = label(el), hint = [spoken([el.id, named(cls(el)), el.getAttribute('data-theme-toggle') !== null ? 'theme' : '', el.name || '', said].join(' ')), signs(el)].join(' ');
    if (said.length > 60 && el.localName !== 'select' || risky(el)) continue;
    let score = DARK.test(said) ? 3 : SWITCH.test(hint) || !said && /\b(dark|theme|night)\b/i.test(hint) ? 2 : 0;
    if (el.localName === 'select') score = [...el.options].some(o => /dark|深色|暗/i.test(o.text + o.value)) ? 3 : 0;
    if (!score) continue;
    if (el.localName === 'label' && el.control && el.control !== el && visible(el.control)) continue;
    const seen = visible(el) || el.localName === 'input' && el.labels && [...el.labels].some(visible);
    if (seen || hidden && score && el.localName !== 'label') out.push({id: id(el), label: said || words(el.textContent).slice(0, 40) || name(el), score, select: el.localName === 'select', name: name(el), hidden: !seen, last: other[0].test(said + ' ' + hint) && !other[1].test(said + ' ' + hint)});
  }
  return out.sort((a, b) => a.last - b.last || a.hidden - b.hidden || b.score - a.score).slice(0, 4);  // two buttons, a sun and a moon: the right one first
};
O.darkChoice = () => { for (const el of document.querySelectorAll('[role=menuitem],[role=menuitemradio],[role=option],[role=radio],[role=tab],button,li,a:not([href]),label')) if (visible(el) && /^\W*(dark|night|dark mode|深色|暗色|夜间|深色模式)\W*$/i.test(label(el))) return id(el); return null; };
O.pick = i => { const s = O.els[i], o = [...s.options].find(o => /dark|深色|暗/i.test(o.text + o.value)); Object.getOwnPropertyDescriptor(HTMLSelectElement.prototype, 'value').set.call(s, o.value); s.dispatchEvent(new Event('input', {bubbles: true})); s.dispatchEvent(new Event('change', {bubbles: true})); return 1; };
O.spot = i => { const e = O.els[i]; if (!e || !e.isConnected) return null; let r = e.getBoundingClientRect(); if (r.top < 0 || r.bottom > H() || r.left < 0 || r.right > W()) { e.scrollIntoView({block: 'center', behavior: 'instant'}); r = e.getBoundingClientRect(); } if (r.width < 2 && e.labels && e.labels[0]) r = e.labels[0].getBoundingClientRect(); return [r.left + r.width / 2, r.top + r.height / 2]; };
O.named = (k, said) => { const i = O.find(k); if (i !== null && label(O.els[i]) === said) return i; const t = O.tabs().find(t => t.label === said); return t ? t.id : i; };  // the page may have got another button since
O.hit = (i, x, y) => { let e = document.elementFromPoint(x, y); while (e && e.shadowRoot && e.shadowRoot.elementFromPoint(x, y) && e.shadowRoot.elementFromPoint(x, y) !== e) e = e.shadowRoot.elementFromPoint(x, y); const t = O.els[i]; return !!e && (e === t || inside(t, e) || inside(e, t) && e.matches('label,button,a,[role=button]') || [...(t.labels || [])].some(l => l === e || inside(l, e))); };  // would a click there reach it?
O.where = () => { let s = ''; for (const e of O.els) if (e.isConnected) { const r = e.getBoundingClientRect(); s += (r.left | 0) + ',' + (r.top | 0) + ',' + (r.width | 0) + ';'; } return s; };  // has anything moved?
O.find = k => { let e = document.documentElement; for (const n of k.split('/')) { e = e && e.children[+n]; } return e ? id(e) : null; };
// in the frame that all pages share, such as the bar on top: once is enough. A header inside of the content belongs to that page alone
const shared = el => { let yes = false; for (let e = up(el); e; e = up(e)) { if (e.matches('main,article,section,dialog,[role=main],[role=dialog]')) return false; if (e.matches('header,nav,aside,footer,[role=banner],[role=navigation],[class*=sidebar i],[class*=navbar i],[class*=topbar i]')) yes = true; } return yes; };
const OPENS = /\b(menu|more|options?|settings|preferences|filters?|sort|open|show|view|details|help|info|about|profile|account|notifications?|search|add|new|create|edit|compose|preview|shortcuts|choose|select|pick|invite|share)\b|菜单|更多|选项|设置|筛选|排序|打开|查看|详情|帮助|关于|账户|通知|搜索|新建|添加|新增|编辑|选择|分享|⋯|…|⋮|☰/i;
// "New chat" in the bar at the side is no page: it makes something. "Sync" starts something. "New arrivals" and "Sync history" are pages
const first = s => '^[^\\p{L}\\p{N}]*(?:' + s + ')', done = '[^\\p{L}\\p{N}]*$';
const MAKES = new RegExp(first('(?:new(?! (?:arrivals|releases|features|products|messages|orders|in)\\b)|create|add(?!-?ons?\\b)|compose)\\b|新建|新增|新对话|新聊天|新会话|开启新|添加|创建|发起') + '|^\\s*[+＋➕]\\s*$', 'iu');
const STARTS = new RegExp(first('(?:start|stop|sync|synchroni[sz]e|refresh|reload|import|export|invite|share|join(?! us\\b)|follow|unfollow|like|vote|accept|decline|generate|duplicate|clone|enable|disable|retry|undo|redo|claim|redeem|mark|clock (?:in|out)|check (?:in|for))\\b|(?:connect|update|pause|resume|record) \\p{L}|开始|同步|刷新|导入|导出|邀请|分享|加入(?!我们)|点赞|生成|签到|打卡|领取|标记|全部已读|一键|立即|启用|开启|禁用|撤销|重试|复制|更新(?=\\p{L})'), 'iu');
const ABOUT = new RegExp('(?:\\b(?:history|settings|status|logs?|results|jobs|guide)|记录|历史|设置|状态|日志|结果|列表)' + done, 'iu');
const acts = el => { const s = label(el); return el.matches('[hx-post],[hx-put],[hx-patch],[hx-delete]') || (el.matches('[role=tab]') ? /^\s*[+＋➕]|\b(add|new|create)\b.*\btab\W*$/i.test(s) : MAKES.test(s) || STARTS.test(s) && !ABOUT.test(s)); };
O.openers = extra => {
  const out = [], seen = new Set();
  for (const el of document.querySelectorAll('button,[role=button],summary,[aria-haspopup],[aria-expanded],[popovertarget],[role=combobox],[data-bs-toggle],[data-state=closed],[data-tooltip],[data-tip],[aria-describedby],[class*=tooltip i],[onmouseenter],[onmouseover]')) {
    if (!visible(el) || off(el)) continue;
    const said = label(el), asked = extra && said.toLowerCase().includes(extra.toLowerCase());
    if (el.localName === 'a' && el.href && !/^#?$/.test(el.getAttribute('href'))) continue;
    if (!asked && (risky(el) || DARK.test(said) || /\b(sun|moon)\b/i.test(signs(el)) || said.length > 60)) continue;
    if (el.form && el.type === 'submit' && !asked) continue;
    const pop = el.getAttribute('aria-haspopup'), told = el.localName === 'summary' && !el.parentElement.open || pop && pop !== 'false' || el.getAttribute('aria-expanded') === 'false' || el.hasAttribute('popovertarget') || el.getAttribute('data-state') === 'closed' || /dropdown|modal|offcanvas|collapse/.test(el.getAttribute('data-bs-toggle') || '');
    const tip = el.matches('[data-tooltip],[data-tip],[aria-describedby],[class*=tooltip i],[onmouseenter],[onmouseover],[data-bs-toggle=tooltip]');
    const icon = !said && el.querySelector('svg,i,img');
    if (!(asked || told || tip || (OPENS.test(said) || MAKES.test(said) && shared(el)) && el.matches('button,[role=button]') || icon && el.matches('button,[role=button]'))) continue;
    const sig = said || name(el) + el.innerHTML.length;
    if (seen.has(sig)) continue;
    seen.add(sig);
    out.push({id: id(el), key: path(el), shared: shared(el), label: said || name(el), hover: tip && !told, score: asked ? 5 : told ? 4 : tip ? 3 : said ? 2 : 1});
  }
  return out.sort((a, b) => b.score - a.score);
};
O.remember = () => { O.was = new Set([...walk(document.body)].filter(e => visible(e) && +css(e).opacity > .05)); O.url = location.href; return O.was.size; };
O.fresh = () => {  // what is there now that was not there before the click: only the outermost ones
  const now = [...walk(document.body)].filter(e => !O.was.has(e) && visible(e) && +css(e).opacity > .05), set = new Set(now);
  const out = now.filter(e => { for (let p = up(e); p; p = up(p)) if (set.has(p)) return false; const r = e.getBoundingClientRect(); return r.width > 8 && r.height > 8 && r.bottom > 0 && r.top < H(); });
  const theme = document.querySelector('.dark,[data-theme=dark],[data-mode=dark],[data-bs-theme=dark]');
  return {ids: out.slice(0, 12).map(id), names: out.slice(0, 3).map(name), floats: out.some(e => { for (let p = e; p; p = up(p)) if (/fixed|absolute/.test(css(p).position)) return true; return e.localName === 'dialog'; }), moved: location.href !== O.url, outside: theme && theme !== document.documentElement && theme !== document.body ? out.some(e => !inside(theme, e)) && name(theme) : ''};
};
// A link is opened, not pressed, and then nothing can stop it any more. So the words count, the address, the icon, and what the frameworks add.
const last = /\/(delete|remove|destroy|(log|sign)[-_]?(out|off))\/?$|\/[^/]+\/[^/]+\/((un)?follow|(up|down)?vote)\/?$|\/(\d+|[\da-f-]{8,})\/(approve|reject|cancel|archive|restart|deploy|run|clear|pay|buy|toggle)\/?$/i, asksFirst = '[data-confirm],[data-turbo-confirm],[data-method]:not([data-method=get i]),[data-turbo-method]:not([data-turbo-method=get i]),[onclick*="confirm("]';
const CART = /\badd to (my |your )?(cart|basket|bag)\b/i, BIN = /\b(trash|garbage|bin|delete|remove)\b|🗑|🚪/i;
const route = u => /^#!?\//.test(u.hash) ? u.hash : '';
const away = (a, u) => {
  const said = label(a), all = words(a.textContent || ''), r = route(u), where = r ? r.replace(/^#!?/, '') : u.pathname;
  const at = spoken((u.pathname + ' ' + u.search + ' ' + r).replace(/[?&=+]|%[0-9a-f]{2}/gi, ' '));
  const marks = spoken([a.id, a.getAttribute('data-action') || '', ...cls(a).split(/\s+/).filter(k => !/^remove[-_]?(underline|style|decoration|margin|padding|border|outline|radius|bg|background|gap|shadow)/i.test(k))].join(' '));
  if (a.matches(asksFirst) || last.test(u.pathname) || last.test(r) || leaves(said) || all.length < 60 && leaves(all)) return true;
  if (!ASKS.test(said) && (OUT.test(at) || GONE.test(at)) || OUT.test(marks + ' ' + signs(a)) || GONE.test(marks)) return true;
  if (CART.test(at + ' ' + marks) || /^\W*add to (my |your )?(cart|basket|bag)\b|^[^\p{L}]*(加入|加到|放入)购物车/iu.test(said)) return true;
  // only a picture of a bin, and no word. In a mail app it may be the way to the page with what was thrown away: then the address says so
  return !/\p{L}{2}/u.test(said + ' ' + all) && !/^\/([a-z]+\/)?(trash|bin|deleted)\/?$/i.test(where) && BIN.test([signs(a), said, all, ...[...a.querySelectorAll('img')].map(e => spoken((e.getAttribute('src') || '').replace(/^data:.*/, '').split('/').pop()))].join(' '));
};
O.links = () => { const out = new Map(); for (const a of document.querySelectorAll('a[href]')) { let u; try { u = new URL(a.href); } catch (e) { continue; } if (u.origin !== location.origin || a.hasAttribute('download') || away(a, u) || /\.(pdf|zip|png|jpe?g|svg|webp|gif|mp4|csv|json|xml|txt|md|dmg|exe)$/i.test(u.pathname)) continue; const k = u.pathname + u.search + route(u); if (!out.has(k)) out.set(k, label(a)); } return [...out].slice(0, 200); };
O.risky = risky;
const inBars = () => [...document.querySelectorAll('nav button,aside button,[role=tablist] [role=tab],[role=navigation] button,header button,[class*=sidebar i] button,[class*=tabs i] button')].filter(el => { const s = label(el); return visible(el) && !off(el) && s && s.length < 28 && !risky(el) && !DARK.test(s) && !(el.form && el.type === 'submit') && !el.hasAttribute('aria-haspopup') && el.getAttribute('aria-selected') !== 'true'; });
O.tabs = () => inBars().filter(el => !acts(el)).map(el => ({id: id(el), key: path(el), label: label(el)})).slice(0, 12);
O.unpressed = () => [...new Set(inBars().filter(el => acts(el) && !OPENS.test(label(el)) && !MAKES.test(label(el)) && !el.hasAttribute('aria-expanded')).map(label))].slice(0, 12);  // the others are pressed later, when nothing can be sent

// ---- states: pointed at, focused, chosen
O.hovers = () => {
  const out = [], hosts = new Set(), seen = new Set();
  for (const r of everyRule()) {
    if (!r.style || ![...r.style].some(p => /color|background|^--/.test(p))) continue;
    const sel = whole(r);
    if (!/:hover/.test(sel)) continue;
    for (const part of sel.split(/,(?![^(]*\))/)) {
      if (!/:hover/.test(part) || /::/.test(part)) continue;
      const host = part.slice(0, part.lastIndexOf(':hover')).trim();
      if (!host || host === '*' || hosts.has(host)) continue;
      hosts.add(host);
      let found, n = 0; try { found = document.querySelectorAll(host.replace(/(?<!\\):(hover|focus-visible|focus|active)/g, '')); } catch (e) { continue; }
      for (const el of [...found].slice(0, 200)) {
        const k = el.localName + cls(el) + cls(up(el) || el), q = cut(el.getBoundingClientRect());
        if (seen.has(k) || !visible(el) || !big(q, 8, 8) || off(el)) continue;
        seen.add(k); out.push(id(el));
        if (++n > 3) break;
      }
    }
  }
  return out.slice(0, 40);
};
O.colours = i => { const el = O.els[i], out = []; for (const e of walk(el)) { if (out.length > 8 || !visible(e) || off(e)) continue; const t = words(own(e).map(n => n.data).join(' ')); if (!t || !/[\p{L}\p{N}]/u.test(t)) continue; const s = css(e), b = under(e), c = rgba(e instanceof SVGElement ? s.fill : s.webkitTextFillColor); if (b) { const f = c[3] * chain(e)[0]; out.push({...base(e), says: t.slice(0, 60), bg: b.map(Math.round), fg: [0, 1, 2].map(k => Math.round(c[k] * f + b[k] * (1 - f))), size: parseFloat(s.fontSize), bold: +s.fontWeight >= 700}); } } return {el: base(el), texts: out, box: round(cut(el.getBoundingClientRect())), bg: rgba(css(el).backgroundColor)}; };
O.focusable = () => { const seen = new Set(), out = []; for (const el of document.querySelectorAll('a[href],button,input:not([type=hidden]),select,textarea,summary,[tabindex="0"]')) { if (!visible(el) || off(el)) continue; const q = cut(el.getBoundingClientRect()), k = el.localName + el.type + cls(el); if (!big(q, 10, 10) || seen.has(k) || q[0] < 1 || q[1] < 1 || q[0] + q[2] > W() - 1 || q[1] + q[3] > H() - 1) continue; seen.add(k); out.push({...base(el), rect: round(q)}); if (out.length >= 24) break; } return out; };
O.chosen = () => {
  const out = [], seen = new Set(), look = e => { const s = css(e), q = p => { const z = css(e, p); return z.content !== 'none' && z.content !== 'normal' ? rgba(z.backgroundColor) : null; }; return {bg: rgba(s.backgroundColor), under: under(e), fg: rgba(s.webkitTextFillColor), line: ['Top', 'Right', 'Bottom', 'Left'].map(d => parseFloat(s['border' + d + 'Width']) ? rgba(s['border' + d + 'Color']) : null), shadow: s.boxShadow, bold: s.fontWeight, deco: s.textDecorationLine, before: q('::before'), after: q('::after'), kids: [...e.children].slice(0, 4).map(k => rgba(css(k).webkitTextFillColor).join())}; };
  for (const el of document.querySelectorAll('[aria-selected=true],[aria-current]:not([aria-current=false]),[aria-pressed=true],[role=radio][aria-checked=true],[data-state=active],[data-state=on],.active,.selected,.is-active,.is-selected,.current')) {
    if (!visible(el) || off(el) || !big(cut(el.getBoundingClientRect()), 8, 8)) continue;
    const same = o => o && o !== el && o.localName === el.localName && visible(o) && !o.matches('[aria-selected=true],[aria-current]:not([aria-current=false]),[aria-pressed=true],[aria-checked=true],[data-state=active],[data-state=on],.active,.selected,.is-active,.is-selected,.current');
    let other = [...el.parentElement.children].find(same);
    if (!other && el.parentElement.parentElement) other = [...el.parentElement.parentElement.children].map(c => c.querySelector(':scope > ' + el.localName)).find(same);
    const k = el.localName + cls(el);
    if (!other || seen.has(k)) continue;
    seen.add(k);
    out.push({...base(el), a: look(el), b: look(other), rect: round(cut(el.getBoundingClientRect()))});
    if (out.length > 8) break;
  }
  return out;
};
O.selected = () => {
  let rule = null;
  for (const r of everyRule()) if (r.style && r.style.length && /::selection/.test(whole(r))) rule = r;
  if (!rule) return null;
  let best = null;
  for (const e of walk(document.body)) { const t = own(e).map(n => n.data).join('').trim(); if (t.length > 12 && visible(e) && under(e) && !/^(BUTTON|A|LABEL)$/.test(e.tagName)) { best = e; break; } }
  if (!best) return null;
  const s = css(best, '::selection'), b = under(best), c = rgba(s.backgroundColor), f = rgba(s.color);
  return {...base(best), bg: b.map(Math.round), over: [0, 1, 2].map(k => Math.round(c[k] * c[3] + b[k] * (1 - c[3]))), fg: f, rule: whole(rule), given: rule.style.cssText.slice(0, 120), rect: round(cut(best.getBoundingClientRect()))};
};
O.about = i => {  // where this element comes from, when the framework tells
  let el = O.els[i];
  const out = {cls: cls(el), text: words(own(el).map(n => n.data).join(' ')).slice(0, 80), id: el.id, tag: el.localName, inline: el.getAttribute('style') || '', aria: el.getAttribute('aria-label') || el.getAttribute('alt') || ''};
  for (let e = el, n = 0; e && n < 12; e = up(e), n++) {
    if (e.__svelte_meta && e.__svelte_meta.loc) { out.file = e.__svelte_meta.loc.file; out.line = e.__svelte_meta.loc.line; break; }
    const k = Object.keys(e).find(k => k.startsWith('__reactFiber$'));
    if (k) { const f = e[k]; if (f._debugSource) { out.file = f._debugSource.fileName; out.line = f._debugSource.lineNumber; break; } const st = f._debugStack && String(f._debugStack.stack || ''); if (st) { const m = st.split('\n').map(l => /(https?:\/\/[^\s)]+?):\d+:\d+/.exec(l)).filter(m => m && !/node_modules|\/@|\.vite\/|chunk-/.test(m[1]))[0]; if (m) { out.file = decodeURIComponent(new URL(m[1]).pathname); break; } } }
    const v = e.__vueParentComponent; if (v && v.type && v.type.__file) { out.file = v.type.__file; break; }
  }
  const around = []; for (let e = up(el), n = 0; e && n < 3 && e !== document.body; e = up(e), n++) around.push(cls(e)); out.around = around;
  return out;
};
// The shape inside a drawing that can be seen least on this ground, and what colours it.
O.shape = (i, bg) => {
  const lum = c => { const f = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(c[0]) + .7152 * f(c[1]) + .0722 * f(c[2]); }, b = lum(bg);
  let best = null, low = 99;
  for (const e of O.els[i].querySelectorAll('path,circle,rect,line,polyline,polygon,ellipse,use')) {
    const s = css(e), r = e.getBoundingClientRect();
    if (r.width + r.height < 3 || e.closest('defs,clipPath,mask')) continue;
    for (const k of ['fill', 'stroke']) { if (s[k] === 'none' || /url/.test(s[k]) || k === 'fill' && e.localName === 'line') continue; const c = rgba(s[k]); if (c[3] < .1) continue; const v = lum(c), q = (Math.max(v, b) + .05) / (Math.min(v, b) + .05); if (q < low) { low = q; best = [e, k, s[k], c]; } }
  }
  if (!best) return null;
  O.last = best[0];
  return [best[1], best[2], best[3]];
};
O.sheets = () => [...document.querySelectorAll('style')].map(s => s.getAttribute('data-vite-dev-id') || s.getAttribute('data-href') || '');
O.tell = i => { const r = O.els[i].getBoundingClientRect(); return [r.left + scrollX, r.top + scrollY, r.width, r.height]; };
})();
