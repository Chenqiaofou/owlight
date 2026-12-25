"""Open the pages, switch them to dark, and look at every part: light first, then dark, in the same places."""
import base64
import json
import re
import threading
import time
import urllib.parse
from pathlib import Path

import judge
from browser import Browser, Gone, NoPicture, Tab

HERE = Path(__file__).resolve().parent
PAGE, EYE = (HERE / 'page.js').read_text(encoding='utf-8'), (HERE / 'eye.js').read_text(encoding='utf-8')
FLASH = r'''(() => { if (top !== window) return; const log = window.__owlflash = [], cx = document.createElement('canvas').getContext('2d', {willReadFrequently: true});
const lum = s => { cx.clearRect(0, 0, 1, 1); cx.fillStyle = s; cx.fillRect(0, 0, 1, 1); const d = cx.getImageData(0, 0, 1, 1).data; if (d[3] < 128) return null; const f = v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4; return .2126 * f(d[0]) + .7152 * f(d[1]) + .0722 * f(d[2]); };
const at = (x, y) => { for (const e of document.elementsFromPoint(x, y)) { const v = lum(getComputedStyle(e).backgroundColor); if (v !== null) return v; } const h = document.documentElement; const s = getComputedStyle(h).colorScheme, m = document.querySelector('meta[name="color-scheme"]'); const t = s !== 'normal' ? s : m ? m.content : ''; return /dark/.test(t) && (!/light/.test(t) || matchMedia('(prefers-color-scheme:dark)').matches) ? .01 : 1; };
const go = () => { if (document.documentElement) { const w = innerWidth, h = innerHeight, v = [at(w / 2, h - 6), at(6, h / 2), at(w - 6, h / 2)].sort((a, b) => a - b)[1]; log.push([Math.round(performance.now()), Math.round(v * 100) / 100, document.styleSheets.length, document.body ? document.body.innerText.trim().length : 0]); } if (performance.now() < 5000) requestAnimationFrame(go); };
requestAnimationFrame(go); })()'''
NAMES = {'background-color': ('background-color', 'background', 'background-image'), 'box-shadow': ('box-shadow',), 'fill': ('fill',), 'stroke': ('stroke',), 'color': ('color', '-webkit-text-fill-color'), 'outline-color': ('outline', 'outline-color', 'box-shadow', 'border-color', 'outline-style', 'outline-width')}
WORDS = '(document.querySelector("main,[role=main]")||document.body).innerText.replace(/\\s+/g," ")'
PASSED = ('color', '-webkit-text-fill-color', 'fill', 'stroke')


def plain(selector):
    """Without the marks that Vue, Svelte and Astro add."""
    return re.sub(r'\[data-v-[0-9a-f]+\]|\.svelte-[\w-]+|\.astro-[\w-]+|\[data-astro-cid-[\w-]+\]|:where\(\)', '', selector)


def full(rule):
    """The whole selector, also when the rule is written inside another one."""
    text = rule['selectorList']['text']
    for up in rule.get('nestingSelectors') or []: text = text.replace('&', up) if '&' in text else f'{up} {text}'
    return text


def names(prop):
    if prop.startswith('border-'):
        side = prop.split('-')[1]
        return (prop, 'border', 'border-color', f'border-{side}', 'border-block-color', 'border-inline-color', 'border-block', 'border-inline')
    return NAMES.get(prop, (prop,))


class Look:
    """One visit to the whole app."""

    def __init__(self, browser, project, say=lambda s: None, session=None, size=(1280, 800), keep=None):
        self.b, self.project, self.say, self.size, self.keep = browser, project, say, size, keep
        self.contexts = dict(light=browser.context(), dark=browser.context())
        self.how, self.session, self.lock, self.opened, self.blocked = None, session, threading.Lock(), set(), []
        self.pressed, self.unseen = {}, []  # what was opened on which page; the pages without a picture
        self.missed = []  # the same, as places, to look at them the next time
        self.sheets, self.parts = {}, set()  # parts further down that the last visit has pictures of

    # ------------------------------------------------------------ tabs

    def tab(self, theme):
        t = Tab(self.b, self.contexts[theme], self.size)
        t.theme, t.css = theme, {}
        t.on['CSS.styleSheetAdded'] = lambda p: t.css.__setitem__(p['header']['styleSheetId'], p['header'])
        t.ask('CSS.disable'); t.ask('CSS.enable')
        t.scheme(theme)
        t.ask('Page.addScriptToEvaluateOnNewDocument', source=PAGE + ';window.open=()=>null;')
        if self.session:
            if self.session.get('cookies'): t.ask('Network.setCookies', cookies=self.session['cookies'])
            t.ask('Page.addScriptToEvaluateOnNewDocument', source='(()=>{const s=%s[location.origin];if(!s||sessionStorage.__owl)return;for(const[k,v]of s.local)if(localStorage.getItem(k)===null)localStorage.setItem(k,v);for(const[k,v]of s.session)sessionStorage.setItem(k,v);sessionStorage.__owl=1})()' % json.dumps(self.session.get('storage', {})))
        return t

    def eye(self):
        t = Tab(self.b, None, (200, 200))
        t.js(EYE + ';1')
        return t

    def go(self, tab, place):
        """Open a place: an address, and perhaps a button in the menu of a page that has only one address."""
        tab.css.clear()
        tab.open(place['url'])
        if not tab.js('!!window.__owl'): tab.js(PAGE + ';1')
        self.switch(tab)
        if place.get('tab'):
            i = tab.js(f'__owl.named({json.dumps(place["tab"]["key"])},{json.dumps(place["tab"]["label"])})')
            p = i is not None and tab.js(f'__owl.spot({i})')
            if not p or not tab.js(f'__owl.hit({i},{p[0]},{p[1]})'): raise Gone('the button is not there')
            was = tab.js(WORDS)
            tab.click(*p)
            tab.settle(4)
            if tab.js(WORDS) == was: raise Gone('nothing changes')
            tab.hover(1, 1)

    def switch(self, tab):
        """Make the page dark (or light) the way that was found at the start."""
        h = self.how
        if not h: return
        if tab.theme == 'dark' and h['kind'] == 'mark': tab.js(f'__owl.mark({json.dumps(h["mark"])})'); tab.settle(2)
        elif h['kind'] == 'button' and (tab.theme == 'dark') != h.get('dark_first', False) and not self.is_on(tab, h): self.press(tab, h['label'])

    def is_on(self, tab, h):
        now = tab.js('__owl.theme()')
        for part in ('html', 'body', 'saved'):
            for k, v in h['set'].get(part, {}).items():
                if k == 'class':
                    if set(v.split()) - set(now[part].get(k, '').split()): return False
                elif now[part].get(k) != v: return False
        return any(h['set'].values()) or self.shine(tab)['mid'] < .2

    def shine(self, tab, eye=None):
        eye = eye or self.first_eye
        eye.js(f'eye.load({json.dumps({"now": tab.shot()})})')
        return eye.js('eye.page("now")')

    # ------------------------------------------------------------ how does this app become dark?

    def press(self, tab, label=None):
        """Press the button for the theme. Returns its name if there is one."""
        for t in tab.js(f'__owl.toggles(true,{json.dumps(tab.theme)})'):
            if label and t['label'] != label and t['name'] != label: continue
            if t['select']: tab.js(f'__owl.pick({t["id"]})')
            elif t['hidden']: tab.js(f'__owl.els[{t["id"]}].click();1')  # it is in a menu that is closed now
            else:
                p = tab.js(f'__owl.spot({t["id"]})')
                if not p: continue
                if tab.js(f'__owl.hit({t["id"]},{p[0]},{p[1]})'): tab.click(*p)
                else: tab.js(f'__owl.els[{t["id"]}].click();1')
                tab.listen(.25)
                i = tab.js('__owl.darkChoice()')
                p = i is not None and i != t['id'] and tab.theme == 'dark' and tab.js(f'__owl.spot({i})')
                if p: tab.click(*p)
            tab.settle(2)
            tab.hover(1, 1)
            return t['label']
        return None

    def begin(self, url, how=None):
        """Open the first page both ways and find out where the dark comes from."""
        self.first_eye, a, d = self.eye(), self.tab('light'), self.tab('dark')
        place = dict(url=url)
        self.go(a, place); self.go(d, place)
        self.tabs = (a, d)
        light, dark = self.shine(a), self.shine(d)
        facts, was = a.js('__owl.theme()'), d.js('__owl.theme()')
        self.facts = dict(light=facts, dark=was, status=a.status)
        lit, dim = lambda s: s['mid'] > .4, lambda s: s['mid'] < .22
        out = dict(kind='none')
        if how: out = self.told(d, how, was)
        elif lit(light) and dim(dark): out = dict(kind='system')
        elif dim(light) and lit(dark): out = dict(kind='backwards')
        else:
            first = dim(dark)  # dark from the start, whatever the computer says
            t = a if first else d
            before = was if not first else facts
            t.theme = 'dark' if not first else 'light'
            label = self.press(t)
            if label:
                now, seen = t.js('__owl.theme()'), self.shine(t)
                put = {p: {k: v for k, v in now[p].items() if before[p].get(k) != v} for p in ('html', 'body', 'saved')}
                for p in ('html', 'body'):
                    if 'class' in put[p]: put[p]['class'] = ' '.join(x for x in put[p]['class'].split() if x not in before[p].get('class', '').split())
                if (lit(seen) if first else dim(seen)) or re.search(r'light' if first else r'dark|night', json.dumps(put), re.I): out = dict(kind='button', label=label, set=put, dark_first=first)
            if out['kind'] == 'none' and first: out = dict(kind='always')
            if out['kind'] == 'none':
                for m in was['marks']:
                    d.open(url)
                    d.js(f'__owl.mark({json.dumps(m)})'); d.settle(2)
                    if dim(self.shine(d)): out = dict(kind='mark', mark=m); break
            if out['kind'] == 'none' and (was['media'] or was['marks']):
                d.open(url)
                self.first_eye.js(f'eye.load({json.dumps(dict(a=a.shot(), b=d.shot()))})')
                if self.first_eye.js('eye.differ("a","b")') > .02: out = dict(kind='system', half=True)
                elif was['marks']: out = dict(kind='mark', mark=was['marks'][0], half=True)
        self.how = out
        if out['kind'] == 'button':  # is the choice still there after opening the page again?
            t = a if out['dark_first'] else d
            t.reload()
            out['remembers'] = self.is_on(t, out)
        a.theme, d.theme = 'light', 'dark'
        if out['kind'] not in ('none', 'always'):
            for t in (a, d): self.go(t, place)
            self.facts['dark'] = d.js('__owl.theme()')
            self.facts['light'] = a.js('__owl.theme()')
        out['lit'], out['dim'] = self.shine(a)['mid'], self.shine(d)['mid']
        return out

    def told(self, d, how, before):
        kind, _, what = how.partition(':')
        if kind == 'click':
            label = next((t['label'] for t in d.js('__owl.toggles(true)') if what.lower() in t['label'].lower()), None)
            if label: self.press(d, label)
            now = d.js('__owl.theme()')
            return dict(kind='button', label=label or what, set={p: {k: v for k, v in now[p].items() if before[p].get(k) != v} for p in ('html', 'body', 'saved')}, dark_first=False)
        if kind == 'class': return dict(kind='mark', mark='html.' + what.strip('.'))
        if kind == 'attr': return dict(kind='mark', mark='html[' + what.strip('[]').replace('"', '').replace("'", '') + ']')
        return dict(kind='system')

    def button(self, url):
        """The app follows the computer. If it has a button as well: does that work, and is the choice kept?"""
        if self.how['kind'] != 'system': return None
        d = Tab(self.b, self.b.context(), self.size)
        d.theme, d.css = 'dark', {}
        d.ask('Page.addScriptToEvaluateOnNewDocument', source=PAGE + ';window.open=()=>null;')
        try:
            d.scheme('light')
            d.open(url)
            if not any(t['score'] > 2 for t in d.js('__owl.toggles(true)')): return None
            eye = self.eye()
            before, was = self.shine(d, eye)['mid'], d.js('__owl.theme()')
            label = self.press(d)
            now, seen = d.js('__owl.theme()'), self.shine(d, eye)['mid']
            if not label or before < .4: return None
            out = dict(label=label, works=seen < .22)
            if out['works']:
                out['set'] = {p: {k: v for k, v in now[p].items() if was[p].get(k) != v} for p in ('html', 'body', 'saved')}
                d.reload()
                out['remembers'] = self.shine(d, eye)['mid'] < .22
                if out['remembers']: out['flash'] = self.flash(url, d)
            return out
        except Gone: return None
        finally:
            try: d.close()
            except Gone: pass

    def flash(self, url, d=None):
        """Does it shine white before it is dark? Slowed down, the way a phone sees it."""
        given, d = d, d or self.tab('dark')
        try:
            if not given:
                if self.how['kind'] == 'button': d.scheme('light')
                d.open(url)
                if self.how['kind'] == 'button' and not self.is_on(d, self.how): return None
            d.ask('Page.addScriptToEvaluateOnNewDocument', source=FLASH)
            d.ask('Emulation.setCPUThrottlingRate', rate=4)
            d.ask('Network.emulateNetworkConditions', offline=False, latency=60, downloadThroughput=1.5e6, uploadThroughput=1e6)
            d.reload(20)
            log, dev = d.js('window.__owlflash'), d.js('!!document.querySelector("style[data-vite-dev-id],style[data-n-href]")')
            if not log or log[-1][1] > .25: return None
            end = next((i for i in range(len(log) - 1, -1, -1) if log[i][1] > .45), None)
            if end is None: return None
            bright = [r for r in log[:end + 1] if r[1] > .45]
            if all(r[2] == 0 and r[3] == 0 for r in bright) and dev: return None  # only the development server does this: it brings the CSS later
            t0 = bright[0][0]
            return dict(ms=max(16, log[min(end + 1, len(log) - 1)][0] - t0), words=any(r[3] for r in bright))
        except Gone: return None
        finally:
            if not given: d.close()

    # ------------------------------------------------------------ looking

    def measure(self, tab, eye, roots=None):
        for again in range(4):
            tab.js('__owl.calm()')
            items, was, pics = tab.js(f'__owl.collect({json.dumps(roots)})') or [], tab.js('__owl.where()'), {}
            for name, what in (('all', ''), ('words', 'words'), ('none', 'all')):
                tab.js(f'__owl.hide("{what}")')
                pics[name] = tab.shot()
            moved = tab.js('__owl.where()') != was
            tab.js('__owl.free()')
            if not moved: break
            tab.settle(3, .3)  # a picture arrived and pushed everything down: what was measured belongs to something else
        eye.js(f'eye.load({json.dumps(pics)})', wait=60)
        slim = [{k: t[k] for k in ('kind', 'glyph', 'rects', 'colour', 'opacity', 'measured', 'whole', 'radius') if k in t} for t in items]
        for t, m in zip(items, eye.js(f'eye.measure({json.dumps(slim)})', wait=60)): t['m'] = m
        return items, eye.js('eye.page("none")')

    def scan(self, tab, eye, place, light=None, last=False):
        """One place in one theme. With `light`, what was seen there in the light theme, it also says what is wrong.

        When the browser gives no picture, the place is tried again in new tabs. The `last` time, only the part without a
        picture is left out, and `blind` says which.
        """
        self.go(tab, place)
        where, dark = tab.js('[location.pathname + location.search + (/^#!?\\//.test(location.hash) ? location.hash : ""), document.title, location.origin]'), tab.theme == 'dark'
        out = dict(place=place, path=where[0], title=where[1], origin=where[2], status=tab.status, items=[], found=[], alone=[], shots={}, hovers=[], focus=[], chosen=[], popups=[], blind=[])
        out['links'], out['tabs'], out['unpressed'] = tab.js('__owl.links()'), [] if place.get('tab') else tab.js('__owl.tabs()'), tab.js('__owl.unpressed()')
        facts = tab.js('__owl.theme()')
        out['facts'] = {k: facts[k] for k in ('canvas', 'scheme', 'native', 'password', 'fields', 'words')}
        twin = judge.Light(light and light['items'])
        done, cut = set(), {}

        def take(state, roots=None, shift=(0, 0), again=False):
            items, page = self.measure(tab, eye, roots)
            fresh = []
            for t in items:
                k = (state if state.startswith('popup:') else '', t['key'], t['kind'], t['tag'])
                if k in done: continue
                if t.get('partly') and not again and not state.startswith('popup:'): cut[k] = t['id']; continue  # only a part of it is in the window: later
                done.add(k)
                t['state'] = state
                fresh.append(t)
            if dark and light:
                raw, alone = judge.look(fresh, twin, state)
                out['alone'] += alone
                for f in raw: self.add(tab, out, f, state, shift)
            out['items'] += [self.slim(t) for t in fresh]
            return page

        def part(name, do):
            if light and name in light['blind']: out['blind'].append(name); return  # nothing to compare it with
            try: do()
            except NoPicture:
                if not last: raise
                out['blind'].append(name)
                tab.js('__owl.free();scrollTo(0,0)')

        out['page'] = take('page')
        if not place.get('phone'): part('pointed at or focused', lambda: self.states(tab, eye, out, light))
        part('further down', lambda: self.down(tab, out, place, light, take, cut, done))
        self.picture(tab, out, 'page', whole=True)
        part('menus and windows', lambda: self.popups(tab, eye, out, place, light, take, last))
        return out

    def down(self, tab, out, place, light, take, cut, done):
        """What can only be seen after scrolling."""
        for n, s in enumerate(tab.js('__owl.scrollers()')):
            y, step = 0, 0
            while y + s['view'] < s['tall'] - 20 and step < 7:
                y, step = y + int(s['view'] * .85), step + 1
                at = tab.js(f'__owl.scroll({s["id"]},{y})')
                tab.settle(1.5, .1)
                count = len(out['found'])
                take('page' if s.get('page') else f'part{n}:{step}', None, (0, at) if s.get('page') else (0, 0))
                if not s.get('page') and (light is None or s['big'] or len(out['found']) > count or (place['label'], f'part{n}:{step}') in self.parts): self.picture(tab, out, f'part{n}:{step}')
            tab.js(f'__owl.scroll({s["id"]},0)')
        for k, i in [x for x in cut.items() if x[0] not in done][:8]:
            at = tab.js(f'__owl.centre({i})')
            if at: take('page', [i], at, True)
        if cut: tab.js('scrollTo(0,0)')

    def slim(self, t):
        return {k: v for k, v in t.items() if k not in ('lost', 'nested', 'icons', 'src') or k == 'src' and len(v) < 200}

    def add(self, tab, out, f, state, shift=(0, 0)):
        """Keep one finding, with the line of CSS that is behind it."""
        i = f['id']
        if f['prop'] == 'fill' and f.get('svg'):  # the colour sits on a shape inside
            got = tab.js(f'__owl.shape({i},{json.dumps(f["bg"])})')
            if got:
                f['fg'], f['cause'] = got[2][:3], self.cause(tab, '__owl.last', got[0])
                if f['cause'] and f['cause'].get('value', '').lower() == 'currentcolor': f['cause'] = self.cause(tab, f'__owl.els[{i}]', 'color')
            if not f.get('cause') and got: f['cause'] = self.cause(tab, f'__owl.els[{i}]', got[0])
        if not f.get('cause') and f['prop']: f['cause'] = self.cause(tab, f'__owl.els[{i}]', f['prop'])
        f['about'] = tab.js(f'__owl.about({i})')
        r = f.pop('rect')
        f['state'], f['rect'] = state, [round(r[0] + shift[0]), round(r[1] + shift[1]), round(r[2]), round(r[3])]
        out['found'].append(f)

    def cause(self, tab, el, prop):
        """The declaration that wins, as the browser sees it."""
        node = tab.node(el)
        if not node: return None
        try: got = tab.ask('CSS.getMatchedStylesForNode', nodeId=node)
        except Gone: return None
        want = names(prop)
        levels = [(got.get('attributesStyle'), got.get('matchedCSSRules', []), got.get('inlineStyle'))]
        if prop in PASSED: levels += [(None, x.get('matchedCSSRules', []), x.get('inlineStyle')) for x in got.get('inherited', [])]
        for up, (attrs, rules, inline) in enumerate(levels):
            best = None
            for style, rule in [(attrs, None)] + [(m['rule']['style'], m['rule']) for m in rules] + [(inline, None)]:
                for p in (style or {}).get('cssProperties', []):
                    if p['name'] not in want or p.get('disabled') or p.get('parsedOk') is False or not p.get('value') or 'range' not in p and style is not attrs and (rule or {}).get('origin') != 'user-agent' and p.get('text') is None: continue
                    if best and best[0].get('important') and not p.get('important'): continue
                    best = (p, rule, style is inline, style is attrs)
            if not best or best[0]['value'].lower() in ('inherit', 'unset'): continue
            p, rule, inlined, attribute = best
            if rule and rule['origin'] == 'user-agent': return dict(native=True, prop=p['name'], value=p['value'], up=up)
            out = dict(prop=p['name'], value=p['value'].replace(' !important', ''), up=up, inline=inlined, attribute=attribute, selector='')
            if rule:
                out['selector'] = plain(full(rule))  # marks that a compiler has added
                out['dark'] = bool(re.search(r'dark|night', out['selector'])) or any('prefers-color-scheme' in m.get('text', '') for m in rule.get('media', []))
                out['file'], out['line'] = self.locate(tab, rule, p)
            return out
        return None

    def locate(self, tab, rule, p):
        h, r = tab.css.get(rule.get('styleSheetId'), {}), p.get('range') or rule['style'].get('range')
        prop, value = p['name'], p['value'].replace('!important', '').strip()
        line = h.get('startLine', 0) * bool(h.get('isInline')) + r['startLine'] if r else None
        if h.get('sourceMapURL') and r:
            url = h['sourceMapURL'] if h['sourceMapURL'].startswith('data:') else urllib.parse.urljoin(h.get('sourceURL', ''), h['sourceMapURL'])
            with self.lock: file, at = self.project.mapped(url, r['startLine'], r['startColumn'], self.fetch)
            if file: return file, at
        hint = self.project.named(h.get('sourceURL')) if h.get('sourceURL') else None
        if h.get('isInline') and h.get('ownerNode'):
            if h['ownerNode'] not in self.sheets:
                try: attrs = tab.ask('DOM.describeNode', backendNodeId=h['ownerNode'])['node'].get('attributes', [])
                except Gone: attrs = []
                own = dict(zip(attrs[::2], attrs[1::2]))
                self.sheets[h['ownerNode']] = own.get('data-vite-dev-id') or own.get('data-href') or own.get('data-n-href') or ''
            if self.sheets[h['ownerNode']]: hint, line = self.project.named(self.sheets[h['ownerNode']]), r and r['startLine']
        name = plain(full(rule))
        with self.lock: got = self.project.declared(name, prop, value, hint, line + 1 if line is not None else None)
        return got or (None, None)

    def fetch(self, url):
        import urllib.request
        if not local(url): raise OSError('not on this computer')
        return urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url, timeout=5).read()

    # ------------------------------------------------------------ pointed at, focused, chosen

    def force(self, tab, i, *states):
        node = tab.node(f'__owl.els[{i}]')
        if node: tab.ask('CSS.forcePseudoState', nodeId=node, forcedPseudoClasses=list(states))
        return node

    def states(self, tab, eye, out, light):
        dark = tab.theme == 'dark' and light
        tab.js('__owl.calm()')
        for i in tab.js('__owl.hovers()'):
            calm = tab.js(f'__owl.colours({i})')
            if not self.force(tab, i, 'hover'): continue
            now = tab.js(f'__owl.colours({i})')
            now['calm'] = calm['texts']
            out['hovers'].append(now)
            if dark:
                for f in judge.hover(now, next((h for h in light['hovers'] if h['el']['key'] == now['el']['key']), None)): self.add(tab, out, f, 'page')
            self.force(tab, i)
        some = tab.js('__owl.focusable()')
        if some:
            before = tab.shot()
            try:
                for t in some: self.force(tab, t['id'], 'focus', 'focus-visible')
                tab.js('__owl.hide("")')
                after = tab.shot()
            except NoPicture:
                for t in some: self.force(tab, t['id'])
                raise
            eye.js(f'eye.load({json.dumps(dict(calm=before, focus=after))})')
            for t, m in zip(some, eye.js(f'eye.change("calm","focus",{json.dumps([t["rect"] for t in some])})')): t.update(m)
            out['focus'] = some
            if dark:
                for t in some:
                    for f in judge.focus(t, next((x for x in light['focus'] if x['key'] == t['key'] and x['tag'] == t['tag']), None)): self.add(tab, out, f, 'page')
            for t in some: self.force(tab, t['id'])
        out['chosen'], out['selected'] = tab.js('__owl.chosen()'), tab.js('__owl.selected()')
        if dark:
            for t in out['chosen']:
                for f in judge.chosen(t, next((x for x in light['chosen'] if x['key'] == t['key']), None)): self.add(tab, out, f, 'page')
            for f in judge.selection(out['selected'], light.get('selected')): self.add(tab, out, f, 'page')
        tab.js('__owl.free()')

    # ------------------------------------------------------------ menus, windows, tips

    def popups(self, tab, eye, out, place, light, take, last):
        extra = place.get('press')
        if light: todo = light['popups']
        else:
            todo = []
            for o in tab.js(f'__owl.openers({json.dumps(extra)})'):
                with self.lock:
                    same = (o['label'], o['key'], o['hover'], '' if o['shared'] else place['label'])
                    if same in self.opened: continue  # seen on another page. Only in the shared frame: in the content the same word can open something else
                    self.opened.add(same)
                    self.pressed.setdefault(place['label'], set()).add(same)
                todo.append(o)
        for o in todo[:12 if light else 9]:
            try:
                i = tab.js(f'__owl.find({json.dumps(o["key"])})')
                p = i is not None and tab.js(f'__owl.spot({i})')
                if not p or not tab.js(f'__owl.hit({i},{p[0]},{p[1]})'): continue  # something else lies on it, and nobody knows what that would do
                tab.guard(True)
                tab.hover(1, 1); tab.listen(.05)
                tab.js('__owl.remember()')
                tab.hover(*p) if o['hover'] else tab.click(*p)
                tab.listen(.2); tab.settle(2.5, .15)
                got = tab.js('window.__owl && __owl.was ? __owl.fresh() : null')
                for n in range(3 if o['hover'] or o['score'] > 3 else 0):  # a busy computer needs longer
                    if got is None or got['ids'] or got['moved']: break
                    if o['hover']: tab.hover(p[0] + n % 2, p[1])
                    tab.listen(.3); tab.settle(2, .15)
                    got = tab.js('window.__owl && __owl.was ? __owl.fresh() : null')
                if got is None or got['moved']: self.go(tab, place); continue  # it went to another page
                if not got['ids']: continue
                state = 'popup:' + o['label']
                count = len(out['found'])
                take(state, got['ids'])
                for f in out['found'][count:]:
                    f['popup'] = got['floats']
                    if got['outside']: f['outside'] = got['outside']
                self.picture(tab, out, state)
                if not light: out['popups'].append(o)
                tab.key('Escape', 27); tab.hover(1, 1); tab.listen(.25)
                gone = f'!{json.dumps(got["ids"])}.some(i=>{{const e=__owl.els[i];return e.isConnected&&e.checkVisibility({{visibilityProperty:true,opacityProperty:true}})&&e.getBoundingClientRect().width>8}})'
                if not tab.js(gone): self.go(tab, place)
            except Gone as e:
                if isinstance(e, NoPicture):
                    if not last: raise
                    if 'menus and windows' not in out['blind']: out['blind'].append('menus and windows')
                try: self.go(tab, place)
                except Gone: break
            finally:
                try: tab.guard(False)
                except Gone: pass
        if tab.blocked:
            with self.lock: self.blocked += tab.blocked
            tab.blocked = []

    # ------------------------------------------------------------ pictures for people

    def picture(self, tab, out, state, whole=False):
        if not self.keep: return
        tab.js('__owl.calm()')
        w, h = self.size
        if whole: h = min(2600, max(h, tab.js('(document.scrollingElement||document.documentElement).scrollHeight')))
        x, y = (0, 0) if whole else tab.js('[scrollX,scrollY]')
        try: data = tab.shot(clip=(x, y, w, h), scale=1.5, fmt='webp', quality=82, beyond=h > self.size[1])
        except NoPicture: return  # what was measured counts without it
        finally: tab.js('__owl.free()')
        out['shots'][state] = self.keep(data, tab.theme)
        out.setdefault('sizes', {})[state] = [w, h]

    # ------------------------------------------------------------ all pages, several at once

    def renew(self, tabs, label=None):
        """New tabs for ones that give no picture. What was opened on this page may be opened again."""
        for t in tabs: t.close()
        with self.lock: self.opened -= self.pressed.pop(label, set())
        return self.tab('light'), self.tab('dark')

    def tour(self, url, most=12, pages=(), workers=3, press=None, again=(), known=(), more=False):
        """Every page that can be reached. Returns the pages in the order they were found, and the ones left out.

        again: the places of the last visit. Then only these, and what else is there is only named, unless `more` is wanted.
        known: what could not be opened then.
        """
        origin = urllib.parse.urlparse(url)
        base = f'{origin.scheme}://{origin.netloc}'
        queue, later, seen, kinds, results, failed, busy = [], [], {k: None for k in known}, {}, {}, {}, [0]
        gate = threading.Condition()

        def add(place, label, sure=False):
            place['label'] = label
            key = re.sub(r'/index\.html?$', '/', label)
            shape = re.sub(r'(?<=/)(\d+|[0-9a-f]{8}-[0-9a-f-]{20,}|[0-9a-f]{16,}|[\w-]*\d{4,}[\w-]*)(?=/|$|\?)', ':id', label.split('?')[0])
            parent = shape.rsplit('/', 1)[0]
            if seen.get(key) or not sure and (key in seen or kinds.get(shape) or parent.count('/') and kinds.get('in ' + parent, 0) >= 3): return
            seen[key] = place
            kinds[shape] = kinds.get(shape, 0) + 1
            kinds['in ' + parent] = kinds.get('in ' + parent, 0) + 1
            (later if again and not sure and not more else queue).append(place)

        add(dict(url=url, press=press), short(url), True)
        for p in again:  # the places of the last visit, also if the app runs at another port now
            add(dict(p, url=urllib.parse.urljoin(base, short(p['url'])), press=press or p.get('press')), p['label'], True)
        for p in pages: add(dict(url=urllib.parse.urljoin(base, p), press=press), short(urllib.parse.urljoin(base, p)), True)
        order = []

        def work(first):
            tabs, eye = (self.tabs if first else (self.tab('light'), self.tab('dark'))), self.first_eye if first else self.eye()
            while True:
                with gate:
                    while not queue and busy[0]: gate.wait(.2)
                    if not queue or len(order) >= most: gate.notify_all(); break
                    place = queue.pop(0)
                    order.append(place)
                    busy[0] += 1
                label, last = place['label'], False
                try:
                    try: light = self.scan(tabs[0], eye, place)
                    except NoPicture:
                        tabs, last = self.renew(tabs, label), True
                        light = self.scan(tabs[0], eye, place, last=True)
                    if light['status'] >= 400 and len(order) > 1: raise Gone(f'it answers {light["status"]}')
                    if light['path'] != short(place['url']) and re.sub(r'/index\.html?$', '/', light['path']) in seen and not place.get('tab'): raise Gone(f'it leads to {light["path"]}')
                    with gate:
                        if not pages:
                            for path, _ in light['links']: add(dict(url=urllib.parse.urljoin(base, path)), path)
                            if len(order) == 1 or light['path'] == short(url):
                                for t in light['tabs']: add(dict(url=place['url'], tab=t), f'{label} > {t["label"]}')
                        gate.notify_all()
                    try: dark = self.scan(tabs[1], eye, place, light, last)
                    except NoPicture:
                        if last: raise
                        tabs = self.renew(tabs)
                        dark = self.scan(tabs[1], eye, place, light, True)
                    results[label] = dict(label=label, light=light, dark=dark)
                    self.say(f'  {label}')
                except (Gone, OSError) as e:
                    failed[label] = str(e)
                    if isinstance(e, NoPicture): self.unseen.append(label); self.missed.append(place)
                    try: tabs[0].js('1'); tabs[1].js('1'); eye.js('1')
                    except (Gone, OSError):
                        try: tabs, eye = (self.tab('light'), self.tab('dark')), self.eye()
                        except (Gone, OSError): break
                finally:
                    with gate: busy[0] -= 1; gate.notify_all()

        threads = [threading.Thread(target=work, args=(n == 0,), daemon=True) for n in range(max(1, workers))]
        for t in threads: t.start(); time.sleep(.02)
        for t in threads: t.join()
        return [results[p['label']] for p in order if p['label'] in results], failed, [p['label'] for p in queue + later]


def short(url):
    u = urllib.parse.urlparse(url)
    return (u.path or '/') + (f'?{u.query}' if u.query else '') + (f'#{u.fragment}' if re.match('!?/', u.fragment) else '')


def local(url):
    """Is it on this computer?"""
    host = (urllib.parse.urlparse(url).hostname or '').lower()
    return host in ('localhost', '::1', '0.0.0.0') or re.fullmatch(r'127(\.\d{1,3}){3}', host) is not None or host.endswith(('.localhost', '.test'))
