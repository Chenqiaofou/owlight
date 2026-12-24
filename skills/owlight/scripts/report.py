"""The pictures: one sheet with numbers for whoever mends it, and one page with before and after for the user."""
import base64
import html
import json
from pathlib import Path

import hints

HERE = Path(__file__).resolve().parent


def data(folder, name):
    try: return 'data:image/webp;base64,' + base64.b64encode((folder / name).read_bytes()).decode()
    except (OSError, TypeError): return None


def views(state):
    """Every picture: (page, state) -> its size and the names of the files."""
    out = {}
    for page in state['results']:
        for s, name in sorted(page['dark']['shots'].items(), key=lambda x: (x[0] != 'page', x[0].startswith('popup:'))): out[page['label'], s] = dict(size=page['dark']['sizes'][s], dark=name, light=page['light']['shots'].get(s))
    return out


def marks(problems, key):
    """[(number, box)] on one picture. One number is enough for things that sit on each other."""
    out = []
    for n, p in enumerate(problems, 1):
        some = 0
        for f in p['found']:
            if (f['page'], f['state']) == key and some < 4 and not any(near(f['rect'], r) for m, r in out if m == n): out.append((n, f['rect'])); some += 1
    return out


def near(a, b): return abs(a[0] - b[0]) < 24 and abs(a[1] - b[1]) < 24


def sheet(tab, folder, state, path, most=9):
    """All pages in the dark on one picture, with the numbers of the list. Returns how many are on it."""
    all_ = views(state)
    keyed = [(k, v, marks(state['problems'], k)) for k, v in all_.items()]
    some = [x for x in keyed if x[2]] or sorted(keyed, key=lambda x: x[0][1].startswith('part'))
    some = some[:most]
    if not some: return 0
    cols = 1 if len(some) == 1 else 2 if len(some) < 5 else 3
    wide = 1000 if cols == 1 else 720 if cols == 2 else 560
    cells = []
    for (page, s), v, ms in some:
        w = v['size'][0]
        h = min(v['size'][1], max(w * 1.7, max([r[1] + r[3] + 40 for _, r in ms] or [0])))  # as far down as there is something to show
        k = wide / w
        dots = ''.join(f'<div style="position:absolute;left:{(r[0] - 4) * k:.0f}px;top:{(r[1] - 4) * k:.0f}px;width:{(r[2] + 8) * k:.0f}px;height:{(r[3] + 8) * k:.0f}px;border:2px solid #ff3b30;border-radius:6px"><b>{n}</b></div>' for n, r in ms if (r[1]) * k < h * k)
        name = page + (f' · {s[6:]}' if s.startswith('popup:') else '' if s == 'page' else ' · further down')
        cells.append(f'<figure><figcaption>{html.escape(name)}</figcaption><div style="position:relative"><div style="width:{wide}px;height:{h * k:.0f}px;overflow:hidden;border-radius:8px;background:#000"><img style="width:{wide}px;display:block" src="{data(folder, v["dark"])}"></div>{dots}</div></figure>')
    doc = f'''<!doctype html><meta charset=utf-8><style>body{{margin:0;padding:20px;background:#8e8e93;display:grid;grid-template-columns:repeat({cols},{wide}px);gap:16px;width:max-content}}figure{{margin:0}}figcaption{{font:600 15px -apple-system,"Segoe UI",sans-serif;color:#fff;padding:0 0 6px}}b{{position:absolute;left:-10px;top:-12px;background:#ff3b30;color:#fff;font:700 13px/22px -apple-system,"Segoe UI",sans-serif;min-width:22px;text-align:center;border-radius:11px;padding:0 4px;box-sizing:border-box}}</style>{"".join(cells)}'''
    tab.resize(400, 300)
    tab.js(f'document.open();document.write({json.dumps(doc)});document.close();Promise.all([...document.images].map(i=>i.decode().catch(()=>0))).then(()=>1)', wait=60)
    w, h = tab.js('[document.documentElement.scrollWidth,document.documentElement.scrollHeight]')
    k = min(1, 2400 / h, 1960 / w)
    path.write_bytes(base64.b64decode(tab.shot(clip=(0, 0, w, h), scale=k, beyond=True)))
    return len(some)


def page(folder, before, now, diff, path):
    """before-after.html: one file that can be opened with a double click."""
    a, b, pics, out = views(before), views(now), [], []

    def pic(name):
        got = name and data(folder, name)
        if not got: return None
        pics.append(got)
        return len(pics) - 1
    at = {}
    for k in a:
        if k not in b: continue
        ms = marks(before['problems'], k)
        if not ms and k[1] != 'page': continue
        at[k] = len(out)
        out.append(dict(page=k[0], popup=k[1][6:] if k[1].startswith('popup:') else '', size=a[k]['size'], size2=b[k]['size'], dark=[pic(a[k]['dark']), pic(b[k]['dark'])], light=[pic(a[k]['light']), pic(b[k]['light'])], marks=[dict(n=n, r=r) for n, r in ms]))
    if not out: return False
    cards = dict(fixed=[], left=[])
    numbers = {(f['page'], f['state'], f['kind'], f['key']): n for n, p in enumerate(before['problems'], 1) for f in p['found']}
    for p, kind in [(p, 'fixed') for p in diff['fixed']] + [(p, 'left') for p in diff['still'] + diff['new']]:
        en, zh = hints.title(p)
        f = p['found'][0] if p['found'] else {}
        c = dict(en=en, zh=zh, says=f.get('says', '')[:40] if p['kind'] not in ('controls', 'selection') else '', view=at.get((f.get('page'), f.get('state'))), r=f.get('rect'), r2=f.get('rect2'), gone=p.get('gone', False), n=numbers.get((f.get('page'), f.get('state'), f.get('kind'), f.get('key'))))
        if p['kind'] in ('hover', 'focus', 'selection'): c['r'] = None  # a still picture does not show these
        if p['kind'] in ('text', 'hover') and f.get('c'): c.update({'from': f'{f["c"]:.1f}'}, to=f'{f["after"]:.1f}' if f.get('after') else None)
        cards[kind].append(c)
    for k in cards: cards[k].sort(key=lambda c: not c['r'])
    blob = json.dumps(dict(views=out, pics=pics, pages=len(now['results']), light=len(diff['light']), **cards), ensure_ascii=False).replace('</', '<\\/')
    path.write_text((HERE / 'report.html').read_text(encoding='utf-8').replace('/*DATA*/null', blob), encoding='utf-8')
    return True
