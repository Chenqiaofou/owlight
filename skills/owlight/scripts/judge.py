"""Decide what is wrong. A colour is only a problem of the dark mode if the light theme does better in the same place.

What stays out on purpose: disabled things, words that nobody is meant to read, brand colours that are as readable as
in the light theme, white buttons and pictures that may be meant that way (they go to "not sure").
"""
import colour as c

AREA = 2400


def need(t): return 3 if t.get('hint') or t.get('struck') or t['size'] >= 24 or t['size'] >= 18.6 and t['bold'] else 4.5


class Light:
    """The same element in the light theme."""

    def __init__(self, items):
        self.at, self.like = {}, {}
        for t in items or []:
            self.at.setdefault((t['state'], t['key'], t['kind'] == 'box', t['tag']), t)
            self.like.setdefault((t['kind'], t['tag'], t['says'], t['cls']), t)
        self.any = bool(items)

    def twin(self, t):
        return self.at.get((t['state'], t['key'], t['kind'] == 'box', t['tag'])) or (self.like.get((t['kind'], t['tag'], t['says'], t['cls'])) if t['says'] else None)


def found(kind, t, sure=True, **more):
    out = dict(kind=kind, sure=sure, id=t['id'], key=t['key'], tag=t['tag'], name=t['name'], cls=t['cls'], says=t['says'], rect=(t.get('rects') or [t.get('rect')])[0], logo=t.get('logo', False))
    out.update(more)
    return out


def look(items, light, state):
    """Everything that is wrong among the things that can be seen now. Returns (findings, things left alone)."""
    out, alone, left = [], [], {}
    boxes = [t for t in items if t['kind'] == 'box']
    # ---- blocks that kept their light colour
    for t in boxes:
        was, m = light.twin(t), t['m']
        if not was or t['part'] or t['line']: continue
        own = t['gradient'] or t['bg'][3] > .5
        fill, before = m['fill'], was['m']['fill']
        if not own or c.lum(fill) < .4 or c.far(fill, before) > 14: continue
        if t['off']:
            if c.lum(fill) > .6 and t['rects'][0][2] >= 40: out.append(found('white-button', t, False, off=True, fill=fill, role=t['role'], prop='background-color'))
            continue
        if not t['gradient'] and c.far(c.over(t['bg'], fill), fill) > 60: continue  # what is seen there belongs to something inside it
        left[t['id']] = t
    for t in boxes:
        if t['id'] not in left: continue
        t['nested'] = next((o for o in left.values() if o is not t and t['key'].startswith(o['key'] + '/')), None)
    # ---- words
    for t in items:
        if t['kind'] != 'text': continue
        m, was, n = t['m'], light.twin(t), need(t)
        if m['covered']: continue
        if t['off']: alone.append(('disabled', t['says'], t['name'])); continue
        before = was['m']['c'] if was and not was['m']['covered'] else None
        if m['c'] >= n:
            if m['varied'] and m['lo'] < min(n, 3) and (before is None or was['m']['lo'] >= min(n, 3)): out.append(found('over-picture', t, False, c=m['lo'], need=n, fg=m['fg'], bg=m['bg'], light=before, prop='color', on=t['on']))
            continue
        if before is not None and before < n and m['c'] >= before * .82: alone.append(('faint', t['says'], t['name'])); continue
        more = dict(c=m['c'], need=n, fg=m['fg'], bg=m['bg'], light=before, light_fg=was and was['m']['fg'], light_bg=was and was['m']['bg'], prop=t['prop'], on=t['on'], hint=t['hint'], size=t['size'])
        if t['quiet']: out.append(found('text', t, False, why='hidden from screen readers, so it may be decoration', **more)); continue
        if t['logo'] and m['c'] >= 3: alone.append(('logo', t['says'], t['name'])); continue
        block = left.get(t['on']['id'])
        if block and was and c.far(m['fg'], was['m']['fg']) > 60: block.setdefault('lost', []).append(t); continue
        out.append(found('chart' if t['chart'] else 'text', t, drawing=t.get('drawing') or '', **more))
    # ---- the blocks themselves
    for t in left.values():
        m, lost, area = t['m'], t.get('lost', []), t['rects'][0][2] * t['rects'][0][3]
        outer = t['nested']
        rim = next((b for b, a in zip(t['sides'], light.twin(t)['sides']) if a and b and b[3] > .5 and c.far(a, b) < 14 and c.grey(b) and c.lum(b) > .3), None)  # its border will glare as soon as the block is dark
        more = dict(rim=rim, fill=m['fill'], area=area, lost=[dict(says=x['says'], c=x['m']['c']) for x in lost[:9]], role=t['role'], prop='background-color', shows=t['shadow'], popup=state.startswith('popup:'))
        if lost: out.append(found('block', t, **more)); continue
        if not c.grey(m['fill']) or c.lum(m['fill']) < .55:
            if area >= 200 and c.lum(m['fill']) > .55 and not t['off'] and t['role'] != 'button': out.append(found('pale', t, False, **more))
            continue
        if t['role'] == 'button':
            if not outer: out.append(found('white-button', t, False, **more))
        elif area >= AREA and t['rects'][0][2] >= 40 and t['rects'][0][3] >= 14: out.append(found('block', t, inner=bool(outer), **more))
    # ---- edges that are gone
    for t in boxes:
        was = light.twin(t)
        if not was or t['id'] in left or t['off'] or t['part']: continue
        on = [i for i in range(4) if (t['sides'][i] or was['sides'][i])] or list(range(4))
        if t['line']: on = [1, 3] if t['upright'] else [0, 2]
        pairs = [(was['m']['edge'][i], t['m']['edge'][i]) for i in on if was['m']['edge'][i] and t['m']['edge'][i]]
        gone = [p for p in pairs if p[0] >= 1.08 and p[1] < (1.06 if t['role'] == 'field' else 1.032)]
        if len(gone) * 2 <= len(pairs) or not gone: continue
        if not t['line'] and not any(was['sides']) and not was['shadow'] and was['bg'][3] < .05: continue
        by = 'line' if t['line'] else 'border' if any(was['sides']) else 'shadow' if was['shadow'] else 'fill'
        strong = max(p[0] for p in gone)
        prop = {'border': 'border-%s-color' % ('top', 'right', 'bottom', 'left')[on[0]], 'shadow': 'box-shadow', 'fill': 'background-color', 'line': 'background-color'}[by]
        colour = next((t['sides'][i] for i in on if t['sides'][i]), None) or t['bg']
        out.append(found('edge', t, by != 'fill' and (strong >= 1.14 or t['role'] == 'field' or by == 'shadow'), by=by, light=strong, c=max(p[1] for p in gone), prop=prop, role=t['role'], fg=c.over(colour, t['m']['fill']), bg=t['m']['fill'], light_fg=next((was['sides'][i] for i in on if was['sides'][i]), None) or was['bg'], popup=state.startswith('popup:')))
    # ---- lines that kept their light colour: quiet by day, glaring in the dark
    for t in boxes:
        was = light.twin(t)
        if was and not (t['off'] or t['part'] or t['meant'] or was['meant']):
            f = glare(t, was)
            if f: out.append(f)
    # ---- icons and pictures
    for t in items:
        if t['kind'] in ('text', 'box'): continue
        m, was = t['m'], light.twin(t)
        if t['off']: alone.append(('disabled', t['says'], t['name'])); continue
        if t.get('glyph'):
            before = was['m']['c'] if was else None
            if m['covered'] or m['share'] < .002 and not was: continue
            if m['c'] < 1.7 and (before is None or before >= m['c'] * 1.5): out.append(found('icon', t, not t['quiet'] or bool(t['says']), c=m['c'], light=before, need=3, fg=m['fg'], bg=m['bg'], prop='color', on=t['on']))
            continue
        if t['kind'] == 'embed':
            shine = sum(m['light']) / len(m['light'])
            if shine > .6: out.append(found('embed', t, False, src=t['src'], light=None))
            continue
        block = left.get(t['on']['id'])
        if t['kind'] == 'icon' and not (was and lost_box(was['m'], m)):
            before = was['m']['top'] if was else None
            if not m['ink'] and not (was and was['m']['ink']): continue
            if m['top'] < 1.9 and (before is None and m['top'] < 1.25 or before and before >= 1.7 and m['top'] < before * .6):
                if block: block.setdefault('icons', []).append(t)
                out.append(found('icon', t, not t['quiet'], c=m['top'], light=before, need=3, fg=m['colour'] or m['bg'], bg=m['bg'], prop=t['prop'], src=t['src'], svg=t['svg'], on=t['on'], picture=t['tag'] == 'img'))
            continue
        if not was: continue
        a, b = was['m'], m
        if (a['nx'], a['ny']) != (b['nx'], b['ny']): continue
        cells = list(zip(a['cells'], b['cells'], a['light'], b['light']))
        ink, blank = [x for x in cells if x[0] >= 1.6], [x for x in cells if x[0] < 1.12]
        gone, weak = [x for x in ink if x[1] < 1.32], [x for x in ink if x[0] >= 3 and x[1] < 2.1]
        chart = t['kind'] == 'canvas' or t['svg'] and (t['text'] or t['rects'][0][2] > 160)
        shine = [x for x in blank if x[2] > .6 and x[3] > .6 and x[1] > 3]
        if t['qr']: alone.append(('QR code', '', t['name'])); continue
        if len(shine) >= max(4, len(cells) * .2): out.append(found('chart' if t['kind'] == 'canvas' else 'white-picture', t, t['kind'] == 'canvas' or t['logo'], white=True, c=1, light=1, need=3, fg=b['colour'] or b['bg'], bg=b['bg'], src=t['src'], prop=t['prop']))
        elif t.get('solid') or t['kind'] != 'canvas' and not t['svg'] and sum(1 for x in cells if x[0] < 1.08 and x[1] < 1.08) < len(cells) * .3: continue  # a photo: nothing of the page shines through
        elif len(ink) >= 4 and (len(gone) >= (max(6, len(ink) * .05) if chart else len(ink) * (.12 if t['logo'] else .22)) or t['kind'] == 'canvas' and len(weak) >= max(3, len(ink) * .15)):
            out.append(found('chart' if chart else 'icon' if t['kind'] == 'icon' else 'picture', t, share=round(max(len(gone), len(weak)) / len(ink), 2), c=min(x[1] for x in gone or weak), light=a['top'], need=3, fg=b['colour'] or b['bg'], bg=b['bg'], src=t['src'], prop=t['prop'], svg=t['svg'], picture=t['tag'] == 'img', canvas=t['kind'] == 'canvas'))
    return out, alone


def glare(t, was):
    """A border or a line that was hardly there in the light, and is the brightest thing around in the dark."""
    if t['line']: some = [(i, t['bg'], was['bg'], 'background-color') for i in ((1, 3) if t['upright'] else (0, 2))]
    else: some = [(i, t['sides'][i], was['sides'][i], 'border-%s-color' % ('top', 'right', 'bottom', 'left')[i]) for i in range(4)] + [(i, t['ring'], was['ring'], 'box-shadow') for i in range(4)]
    best = None
    for i, a, b, prop in some:
        here, there, seen = t['m']['near'][i], was['m']['near'][i], t['m']['edge'][i]
        if not a or not b or not here or not there or not seen: continue
        if prop[:6] == 'border' and c.far(a, t['ink']) < 6 and c.far(b, was['ink']) < 6: continue  # the colour of the text, on purpose
        now, before = [c.over(x[:3] + [x[3] * y['opacity']], g[1]) for x, y, g in ((a, t, here), (b, was, there))]
        dark, day = min(c.ratio(now, g) for g in here), max(c.ratio(before, g) for g in there)
        if max(map(c.lum, here)) > .18 or c.lum(now) <= max(map(c.lum, here)) or seen < max(2.5, dark * .5): continue
        same, tint = c.far(now, before) <= 18, max(now) - min(now)
        if tint > 90 or dark < (4.5 if same else 6) or dark < day * 2.5 or day > (2.8 if same else 1.6): continue
        sure = same and tint <= 36 and 1.06 <= day <= 2 and dark >= day * 3 and t['role'] not in ('field', 'button') and not t['frame']
        if best is None or (sure, dark) > best[:2]: best = (sure, dark, dict(c=round(dark, 2), light=round(day, 2), prop=prop, same=same, role=t['role'], fg=now, light_fg=before, bg=max(here, key=c.lum), light_bg=there[0]))
    return found('bright-line', t, best[0], **best[2]) if best else None


def lost_box(a, b):
    """An icon with a white square behind it that only shows in the dark."""
    if (a['nx'], a['ny']) != (b['nx'], b['ny']): return False
    n = sum(1 for x, y, p, q in zip(a['cells'], b['cells'], a['light'], b['light']) if x < 1.12 and y > 3 and p > .6 and q > .6)
    return n >= max(3, len(a['cells']) * .25)


# ---------------------------------------------------------------- pointed at, focused, chosen, marked

def hover(d, l):
    if not l: return []
    out, calm, was = [], {t['key']: t for t in d['calm']}, {t['key']: t for t in l['texts']}
    for t in d['texts']:
        n = 3 if t['size'] >= 24 or t['size'] >= 18.6 and t['bold'] else 4.5
        now, before = c.ratio(t['fg'], t['bg']), c.ratio(calm[t['key']]['fg'], calm[t['key']]['bg']) if t['key'] in calm else 9
        lt = was.get(t['key'])
        was_calm = calm.get(t['key'])
        if lt and was_calm and now >= min(n, 3.2) and c.lum(t['bg']) > .6 and c.lum(was_calm['bg']) < .1 and c.far(t['bg'], lt['bg']) < 14 and c.grey(t['bg']):  # readable, but it shines like a lamp
            out.append(dict(kind='hover', sure=True, glare=True, id=d['el']['id'], key=d['el']['key'], tag=d['el']['tag'], name=d['el']['name'], cls=d['el']['cls'], says=t['says'], rect=d['box'], c=round(now, 2), need=n, light=round(c.ratio(lt['fg'], lt['bg']), 2), fg=t['fg'], bg=t['bg'], prop='background-color', logo=False))
        if now < min(n, 3.2) and before >= now * 1.35 and lt and c.ratio(lt['fg'], lt['bg']) >= now * 1.35:
            changed = c.far(t['bg'], calm[t['key']]['bg']) > 20 if t['key'] in calm else True
            out.append(dict(kind='hover', sure=True, id=d['el']['id'], key=d['el']['key'], tag=d['el']['tag'], name=d['el']['name'], cls=d['el']['cls'], says=t['says'], rect=d['box'], c=round(now, 2), need=n, light=round(c.ratio(lt['fg'], lt['bg']), 2), fg=t['fg'], bg=t['bg'], prop='background-color' if changed else 'color', logo=False))
            break
    return out


def focus(d, l):
    if not l or l['n'] < l['needs'] * .3 or l['top'] < 1.3: return []
    if d['top'] >= 1.25 and d['n'] >= d['needs'] * .12: return []
    return [found('focus', d, c=d['top'] or 1, light=l['top'], need=3, prop='outline-color')]


def differ(a, b):
    """How well can the chosen one be told from its neighbour?"""
    ground, other = a['under'] or [0, 0, 0], b['under'] or [0, 0, 0]
    out = [c.ratio(ground, other), 1 + c.far(ground, other) / 260, c.ratio(c.over(a['fg'], ground), c.over(b['fg'], other)), 1 + c.far(c.over(a['fg'], ground), c.over(b['fg'], other)) / 260]
    for x, y in list(zip(a['line'], b['line'])) + [(a['before'], b['before']), (a['after'], b['after'])]:
        p, q = c.over(x, ground) if x else ground, c.over(y, other) if y else other
        out.append(c.ratio(p, ground) if c.far(p, ground) > c.far(q, other) + 12 else 1)
    if a['bold'] != b['bold'] or a['deco'] != b['deco']: out.append(1.5)
    if a['shadow'] != b['shadow'] and a['shadow'] != 'none': out.append(1.05)
    if a['kids'] != b['kids']: out.append(1.3)
    return max(out)


def chosen(d, l):
    if not l or not d['a']['under'] or not l['a']['under']: return []
    now, before = differ(d['a'], d['b']), differ(l['a'], l['b'])
    if before < 1.12 or now >= 1.09: return []
    return [found('chosen', d, c=round(now, 2), light=round(before, 2), need=1.2, prop='background-color', bg=d['a']['under'], fg=d['a']['fg'])]


def selection(d, l):
    if not d or not l: return []
    now, before = c.ratio(d['over'], d['bg']), c.ratio(l['over'], l['bg'])
    words, was = c.ratio(d['fg'], d['over']), c.ratio(l['fg'], l['over'])
    if now < 1.13 and before >= 1.13 and c.far(d['over'], d['bg']) < 40: return [found('selection', d, c=round(now, 2), light=round(before, 2), need=1.3, bg=d['bg'], fg=d['over'], rule=d['rule'], given=d['given'], prop='')]
    if words < 3 <= was: return [found('selection', d, c=round(words, 2), light=round(was, 2), need=4.5, bg=d['over'], fg=d['fg'], rule=d['rule'], given=d['given'], words=True, prop='')]
    return []
