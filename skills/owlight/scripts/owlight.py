"""Find what is broken in the dark mode of a web app, and check again after it was mended.

    python3 owlight.py look http://localhost:5173       # the app is running
    python3 owlight.py look .                           # a folder with plain HTML files: they are served from here
    python3 owlight.py look http://localhost:5173       # again, after the changes: what is fixed, what is left, what is new

It opens every page it can reach in the Chrome, Chromium or Edge of this computer, in a window that nobody sees, in the
light and in the dark, and measures what can really be seen. On Windows write python instead of python3.
It ends with 0 (nothing left), 1 (something to fix), 2 (wrong use) or 3 (no browser: nobody has seen the pages).
"""
import argparse
import base64
import functools
import http.server
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

import colour as c
import hints
import judge
import report
import source
import visit
from browser import Browser, Gone, NoPicture, NotSeen

VERSION = '0.1.3'
PORTS = (5173, 3000, 8080, 4321, 8000, 4200, 5000, 3001, 5174, 1234, 8888, 4173, 1313, 9000)


def answers(url, wait=4):
    """What the address says, or None if nobody is there. Never through a proxy."""
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(urllib.request.Request(url, headers={'Accept': 'text/html'}), timeout=wait) as r: return r.read(200_000).decode('utf-8', 'replace')
    except urllib.error.HTTPError as e: return e.read(2000).decode('utf-8', 'replace') or ' '
    except (OSError, ValueError): return None


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *_): pass
    def end_headers(self): self.send_header('Cache-Control', 'no-store'); super().end_headers()


def serve(folder):
    """Plain files, only for this computer, only while this runs."""
    s = http.server.ThreadingHTTPServer(('127.0.0.1', 0), functools.partial(Quiet, directory=str(folder)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    return f'http://127.0.0.1:{s.server_port}/'


def how_to_start(project):
    scripts = project.package.get('scripts') or {}
    name = next((n for n in ('dev', 'start', 'serve', 'develop', 'preview') if n in scripts), None)
    tool = 'pnpm' if (project.root / 'pnpm-lock.yaml').exists() else 'yarn' if (project.root / 'yarn.lock').exists() else 'bun' if (project.root / 'bun.lockb').exists() or (project.root / 'bun.lock').exists() else 'npm'
    if name: return f'{tool} run {name}'
    if (project.root / 'manage.py').exists(): return 'python manage.py runserver'
    if (project.root / 'Gemfile').exists(): return 'bin/rails server'
    return ''


def running():
    out = []
    for p in PORTS:
        text = answers(f'http://localhost:{p}/', .4)
        if text and '<' in text: out.append((p, (re.search(r'<title[^>]*>([^<]*)', text) or ['', ''])[1].strip()))
        if len(out) > 2: break
    return out


def stop(*words, code=2):
    print('\n'.join(words))
    return code


# ---------------------------------------------------------------- two visits, compared

def causes(results, project, how, canvas):
    """What is wrong on the pages, one for every cause, and what the browser draws by itself."""
    problems = hints.gather(results, project, c.lum(canvas) < .5)
    native = next((p for p in problems if p['kind'] == 'controls'), None)
    if c.lum(canvas) > .5 and how['dim'] < .3:
        if not native: native = dict(kind='controls', sure=True, found=[], pages=[results[0]['label']], weight=70); problems.append(native)
        native['parts'] = ['scrollbars'] + sorted({{'text': 'text fields', 'select': 'lists', 'checkbox': 'checkboxes', 'radio': 'radio buttons'}.get(x, x + ' fields') for r in results for x in r['light']['facts']['native']} - {'hidden fields', 'submit fields', 'button fields'})[:6] + (['links'] if any(f['tag'] == 'a' for f in native['found']) else [])
    elif native: native['parts'] = sorted({f['tag'] for f in native['found']})
    return problems


def order(p): return not p['sure'], -p['weight']


def update(before, now, store, project, leave, missed):
    """What the first visit did not see belongs to it from now on, so that every later visit looks at it again. And what may stay is no fault any more, else it would count as mended."""
    known = {r['label'] for r in before['results']}
    extra = json.loads(json.dumps([r for r in now['results'] if r['label'] not in known]))
    for theme in (r[t] for r in extra for t in ('light', 'dark')):
        for s, name in theme['shots'].items():  # the next visit throws the pictures of this one away
            theme['shots'][s] = f'before-{len(known)}-{name}'
            shutil.copyfile(store / name, store / theme['shots'][s])
    before['results'] += extra
    seen = {r['label'] for r in before['results']}
    before['missed'] = list({p['label']: p for p in before['missed'] + missed if p['label'] not in seen}.values())
    before['failed'] = {k: w for k, w in {**before['failed'], **now['failed']}.items() if k not in seen}
    before['leave'] = now['leave']
    for r in before['results']: r['dark']['found'] = [f for f in r['dark']['found'] if marked(f) not in leave]
    if (extra or leave) and before['how']['kind'] != 'none':
        before['problems'] = sorted(causes(before['results'], project, before['how'], before['canvas']) + [p for p in before['problems'] if not p['found'] and p['kind'] != 'controls'], key=order)


def marked(f): return f['kind'], f['tag'], f['cls'], f['says']


def element(page, f, theme='dark'):
    """The same element in another visit."""
    items = page[theme]['items']
    return next((t for t in items if t['key'] == f['key'] and t['tag'] == f['tag'] and (t['says'] == f['says'] or not f['says']) and t['state'] == f['state']), None) \
        or (next((t for t in items if t['says'] == f['says'] and t['tag'] == f['tag'] and (f['kind'] in ('text', 'hover')) == (t['kind'] == 'text')), None) if f['says'] else None) \
        or next((t for t in items if t['key'] == f['key'] and t['tag'] == f['tag'] and t['cls'] == f['cls']), None)


def same(a, b): return a['page'] == b['page'] and a['kind'] == b['kind'] and (a['key'] == b['key'] and a['tag'] == b['tag'] or bool(a['says']) and (a['says'], a['tag']) == (b['says'], b['tag']))


def compare(before, now):
    pages, light = {p['label']: p for p in now['results']}, []
    out = dict(fixed=[], still=[], new=[], unseen=[])
    fresh = [f for p in now['problems'] for f in p['found']]
    kinds = {p['kind'] for p in now['problems']}
    for p in before['problems']:
        if not p['sure']: continue
        if not p['found']: out['still' if p['kind'] in kinds else 'fixed'].append(p); continue
        states = []
        for f in p['found']:
            page = pages.get(f['page'])
            if not page: states.append('unseen'); continue
            if any(same(f, g) for g in fresh): states.append('still'); continue
            t, blank = element(page, f), page['dark'].get('blind')
            if blank and (not t or f['state'] != 'page' and t['state'] != f['state'] or p['kind'] in ('hover', 'focus', 'chosen', 'selection')): states.append('unseen'); continue
            if t:
                f['rect2'] = [round(v) for v in (t.get('rects') or [f['rect']])[0]]
                if t['kind'] == 'text': f['after'] = t['m']['c']
                f['off'] = t['state'] != f['state']
            states.append('fixed' if t or p['kind'] in ('hover', 'focus', 'chosen', 'selection', 'controls') else 'gone')
        p['gone'] = all(s == 'gone' for s in states)
        out['still' if 'still' in states else 'unseen' if 'unseen' in states else 'fixed'].append(p)
    old = [f for p in before['problems'] for f in p['found']]
    was = {p['kind'] for p in before['problems']}
    out['new'] = [p for p in now['problems'] if p['sure'] and (not any(same(f, g) for f in p['found'] for g in old) if p['found'] else p['kind'] not in was)]
    out['still'] = [p for p in now['problems'] if p['sure'] and p not in out['new']]
    for page in before['results']:  # is the light theme still what it was?
        new = pages.get(page['label'])
        if not new: continue
        for t in page['light']['items']:
            if t['kind'] not in ('text', 'box'): continue
            f = dict(t, page=page['label'])
            n = next((x for x in new['light']['items'] if x['key'] == t['key'] and x['tag'] == t['tag'] and x['kind'] == t['kind'] and x['says'] == t['says'] and x['state'] == t['state']), None) or (element(new, f, 'light') if t['says'] and t['kind'] == 'text' else None)
            if not n or n['kind'] != t['kind'] or t['m'].get('covered') or t['m'].get('varied'): continue
            pairs = [(t['m']['fg'], n['m']['fg'], 'text'), (t['m']['bg'], n['m']['bg'], 'behind the text')] if t['kind'] == 'text' else [(t['m']['fill'], n['m']['fill'], 'background')] if t['bg'][3] > .5 else []
            for a, b, what in pairs:
                if c.far(a, b) > 18: light.append(dict(page=page['label'], name=t['name'], says=t['says'], what=what, a=c.hexa(a), b=c.hexa(b), worse=t['kind'] == 'text' and n['m']['c'] < judge.need(t) <= t['m']['c'])); break
    seen = set()
    out['light'] = [x for x in light if not ((x['name'], x['a'], x['b']) in seen or seen.add((x['name'], x['a'], x['b'])))]
    return out


# ---------------------------------------------------------------- no dark mode yet: which colours are there, and what could they become?

def palette(results, project):
    """The colours on the pages by what they are used for, with a value for the dark that can be read."""
    use = dict(surface={}, line={}, text={})

    def add(role, colour, n):
        for k in use[role]:
            if c.far(k, colour) < (6 if role == 'surface' else 12): use[role][k] += n; return
        use[role][tuple(round(v) for v in colour[:3])] = n
    for r in results:
        add('surface', r['light']['page']['colour'], 5_000_000)
        for t in r['light']['items']:
            if t['kind'] == 'text' and not t['m']['covered'] and not t['m']['varied']: add('text', t['m']['fg'], 1)
            elif t['kind'] == 'box':
                if t['bg'][3] > .5 and t['m']['share'] > .3: add('surface', t['m']['fill'], t['rects'][0][2] * t['rects'][0][3])
                for s in t['sides']:
                    if s: add('line', c.over(s, t['m']['fill']), 1)
    out, dark = [], None
    for role in ('surface', 'line', 'text'):
        for colour, n in sorted(use[role].items(), key=lambda x: -x[1])[:7]:
            if role == 'surface':
                plain = c.grey(colour) and c.lum(colour) > .5
                new = c.dark_twin(colour, 'surface', dark) if c.lum(colour) > .5 else list(colour)
                if dark is None: dark = new = c.at_light(colour, .18)
                name = ('page' if not out else 'surface') if plain and max(colour) - min(colour) < 16 or not out else 'tint' if c.lum(colour) > .5 else 'accent'
            elif role == 'line': new, name = c.dark_twin(colour, 'line', dark), 'line'
            else:
                if c.lum(colour) > .8: continue  # white words sit on a colour of their own
                new, name = c.dark_twin(colour, 'text', dark), 'text' if c.grey(colour) else 'accent-text'
            k = sum(1 for x in out if x['base'] == name)
            written = c.hexa(colour)
            where = [n for n, t in project.text.items() if written in t.lower() or re.search(re.escape(re.sub(r'^#(.)\1(.)\2(.)\3$', r'#\1\2\3', written)) + r'(?![0-9a-f])', t.lower())]
            if written == '#757575' and not where: continue  # words in an empty field, in the colour of the browser
            out.append(dict(base=name, name=f'--{name}' + (f'-{k + 1}' if k else ''), light=written, dark=c.hexa(new), ratio=round(c.ratio(new, dark), 1) if role == 'text' else None, files=where[:3]))
    return out


# ---------------------------------------------------------------- the visit

def look(a):
    began, project = time.time(), source.Project(a.project)
    folder = project.root / ('owlight-phone' if a.phone else 'owlight')
    target = a.target or '.'
    project.facts_now = project.facts()
    # ---- what to open
    if not re.match(r'https?://', target) and re.match(r'(localhost|127\.|\[::1\])', target): target = 'http://' + target
    if re.match(r'https?://', target):
        url = target
        if not visit.local(url) and not a.not_local: return stop(f'{url} is not on this computer. owlight opens local addresses, so that nothing real is touched.', 'Start the app here and give its local address. If the user asked for this address, add --not-local.')
        if answers(url, 20) is None:
            start, others = how_to_start(project), running()
            return stop(f'Nothing answers at {url}.', *([f'Start the app first, in the background: {start}'] if start else ['Start the app first.']), *[f'Something is running at http://localhost:{p}' + (f' ({hints.quote(t)})' if t else '') + '. Is it this app?' for p, t in others])
    else:
        path = Path(target).expanduser()
        if not path.exists(): return stop(f'There is no {target} (looked from {Path.cwd().as_posix()}).', f'Give the address of the running app, such as http://localhost:5173, or a folder with an index.html.')
        where = path if path.is_dir() else path.parent
        if path.is_dir() and not (path / 'index.html').exists() or (path / 'package.json').exists() and how_to_start(project) and re.search(r'type="module"[^>]*src="/?src/|src="/src/', (path / 'index.html').read_text(encoding='utf-8', errors='replace') if (path / 'index.html').exists() else 'src="/src/'):
            start, others = how_to_start(project), running()
            html = [n for n in project.text if n.endswith('.html')][:3]
            return stop('Start the app and give its address: ' + (f'{start}   (in the background), then ' if start else '') + hints.command('look', 'http://localhost:PORT'), *[f'Something is running at http://localhost:{p}' + (f' ({hints.quote(t)})' if t else '') + '. Is it this app?' for p, t in others], *([f'Or give a folder with plain HTML. There is {", ".join(html)}'] if html and not start else []))
        url = serve(where) + (urllib.parse.quote(path.name) if path.is_file() and path.name != 'index.html' else '')
    # ---- the last visit
    store = folder / 'data'
    before = None
    if not a.fresh:
        try: before = json.loads((store / 'before.json').read_text(encoding='utf-8'))
        except (OSError, ValueError): pass
        if before and before.get('version') != VERSION: before = None
    stage = 'after' if before else 'before'
    leave = set(map(tuple, (before or {}).get('leave', [])))
    if a.leave:
        try: last = json.loads((store / 'now.json').read_text(encoding='utf-8')) if (store / 'now.json').exists() else before
        except ValueError: last = before
        for n in re.findall(r'\d+', a.leave):
            if last and 0 < int(n) <= len(last['problems']): leave |= {marked(f) for f in last['problems'][int(n) - 1]['found']}
    folder.mkdir(exist_ok=True); store.mkdir(exist_ok=True)
    if not (folder / '.gitignore').exists(): (folder / '.gitignore').write_text('*\n')
    for old in store.glob(stage + '-*.webp'): old.unlink()
    if not before:
        for old in store.glob('after-*.webp'): old.unlink()
        for old in (store / 'now.json', folder / 'before-after.html'):
            if old.exists(): old.unlink()
    count, lock = [0], threading.Lock()

    def keep(data, theme):
        with lock: count[0] += 1; name = f'{stage}-{count[0]:03d}-{theme}.webp'
        (store / name).write_bytes(base64.b64decode(data))
        return name
    try: browser = Browser()
    except NotSeen as e: return only_code(project, str(e), a)
    with browser:
        v = visit.Look(browser, project, session=saved_session(project), size=(390, 844) if a.phone else (1280, 800), keep=keep)
        try: how = v.begin(url, a.dark)
        except NoPicture as e: return only_code(project, f'the page opens, but {e}', a)
        except Gone as e: return stop(f'The page could not be opened: {e}', 'Open it once yourself, or look at what the app prints. Then run this again.')
        first = v.facts['light']
        if first['words'] == 0 and not first['fields']:
            said = v.tabs[0].errors[:2]
            return stop(f'{url} opens, but there is nothing on the page.', *([f'The page says: {hints.quote(s, 200)}' for s in said] or ['Is this the right address? Does the app need something else that is running, such as its API?']))
        extra = {}
        jobs = [] if a.phone or how['kind'] not in ('system', 'button') else [threading.Thread(target=lambda: extra.update(shine=v.flash(url))), threading.Thread(target=lambda: extra.update(button=v.button(url)))]
        for j in jobs: j.start()
        for j in jobs: j.join()
        shine, button = extra.get('shine'), extra.get('button')
        if button: how['also'] = {k: button.get(k) for k in ('label', 'works', 'remembers', 'set')}
        if button and not shine: shine = button.get('flash')
        again = [r['light']['place'] for r in before['results']] + before['missed'] if before and not a.pages else []
        if before: v.parts = {(r['label'], s) for r in before['results'] for s in r['dark']['shots'] if s.startswith('part')}
        results, failed, rest = v.tour(url, max(a.most or 12, len(again)), [p for p in (a.pages or '').split(',') if p], a.workers, a.press, again, before['failed'] if again else (), bool(a.most) and a.most > len(again))
        if not results and v.unseen: return only_code(project, 'the pages open, but the browser gives no picture of them', a)
        if not results: return stop('No page could be looked at.', *[f'  {k}: {w}' for k, w in failed.items()])
        facts = v.facts
        facts['page'] = results[0]['dark']['page']['colour'] if results[0].get('dark') else None
        # ---- what is wrong
        problems = []
        nothing = how['kind'] == 'none'
        if not nothing:
            for r in results: r['dark']['found'] = [f for f in r['dark']['found'] if marked(f) not in leave]
            problems = causes(results, project, how, facts['dark']['canvas'])
            if shine: problems.append(dict(kind='flash', sure=True, found=[], pages=[results[0]['label']], ms=shine['ms'], words=shine['words'], weight=60, fix=boot(how, project)))
            if button and not button['works']: problems.append(dict(kind='toggle', sure=False, found=[], pages=[results[0]['label']], label=button['label'], weight=45, fix='press it yourself. If it is the button for the theme, let it win over the setting of the computer'))
            if how['kind'] == 'button' and not how['remembers'] or button and button['works'] and not button['remembers']: problems.append(dict(kind='forgets', sure=True, found=[], pages=[results[0]['label']], weight=44, fix='save it when it is chosen (`localStorage.theme = "dark"`), and read it again when the page is opened. ' + boot(how, project)[0].upper() + boot(how, project)[1:]))
        else: problems.append(dict(kind='none', sure=True, found=[], pages=[r['label'] for r in results], weight=200))
        problems.sort(key=order)
        state = dict(version=VERSION, url=url, when=time.strftime('%Y-%m-%d %H:%M'), how=how, canvas=facts['dark']['canvas'], problems=problems, results=results, leave=[list(x) for x in leave], failed={k: w for k, w in failed.items() if k not in v.unseen}, missed=v.missed, states=[r['label'] for r in results])
        if before: update(before, state, store, project, leave, v.missed)
        diff = compare(before, state) if before else None
        sheet = folder / 'dark.png'
        try: seen = 0 if nothing else report.sheet(v.first_eye, store, state, sheet)
        except (Gone, OSError): seen = 0
        if diff:
            made = report.page(store, before, state, diff, folder / 'before-after.html')
            (store / 'now.json').write_text(json.dumps(state), encoding='utf-8')
        else: made = False
        (store / 'before.json').write_text(json.dumps(before or state), encoding='utf-8')
        blocked = v.blocked
    return tell(a, project, facts, how, state, diff, dict(sheet=sheet if seen else None, page=folder / 'before-after.html' if made else None, failed=before['failed'] if before else state['failed'], tried=len(results) + len(failed), blind=blind(v.unseen, results), rest=rest, blocked=blocked, seconds=time.time() - began, before=before, url=url, left=len(leave)))


def boot(how, project):
    """The few lines that stop the white flash, for the way this app does it."""
    if how['kind'] != 'button' and (how.get('also') or {}).get('works'): how = dict(how['also'], kind='button')
    if how['kind'] == 'button' and hints.where_dark(how) is None: return 'read the choice in a small script in <head>, and set the same variables on <html> there, before the page is drawn'
    if how['kind'] != 'button': return 'the dark arrives with a script, after the page is drawn. Put the dark colours into the CSS (`@media (prefers-color-scheme: dark)`), and `<meta name="color-scheme" content="light dark">` into <head>'
    key, value = next(iter(how['set'].get('saved', {}).items()), ('theme', 'dark'))
    put, on = 'document.documentElement.classList.add("dark")', ''
    for p in ('html', 'body'):
        for k, v in how['set'].get(p, {}).items():
            if k == 'style': continue
            on = p
            put = f'document.documentElement.classList.add("{v.split()[0]}")' if k == 'class' and v else f'document.documentElement.setAttribute("{k}","{v}")'
    test = f'localStorage.getItem("{key}")==="dark"' if value in ('dark', '"dark"') else f'(localStorage.getItem("{key}")||"").includes("dark")' if 'dark' in value else f'localStorage.getItem("{key}")==={json.dumps(value)}'
    return f'set the theme before the page is drawn, with a small script in <head>, before the CSS: `<script>try{{if({test})' + '{' + put + '}' + '}catch(e){}</script>`' + (' (and let the CSS listen to <html> instead of <body>, which does not exist yet at that moment)' if on == 'body' else '') + '. Then make sure that the app does not take it off again when it starts' + (': `useState(() => document.documentElement.classList.contains("dark"))`, not `useState(false)`' if 'react' in project.deps and 'classList' in put and on != 'body' else '')


def blind(unseen, results):
    """What the browser gave no picture of, so nobody can say anything about it."""
    return unseen + [f'{r["label"]} ({", ".join(r["dark"]["blind"])})' for r in results if r['dark']['blind']]


def tell(a, project, facts, how, state, diff, x):
    problems, results = state['problems'], state['results']
    sure, maybe = [p for p in problems if p['sure']], [p for p in problems if not p['sure']]
    done = 1 if sure else 3 if x['blind'] else 0
    if a.json:
        slim = lambda p: dict(kind=p['kind'], title=hints.title(p)[0], sure=p['sure'], pages=p['pages'], where=hints.places(p, project), now=hints.written(p) if p['found'] else '', fix=p.get('fix') or (hints.fix(p, project, facts, how) if p['found'] or p['kind'] == 'controls' else ''), found=[{k: f.get(k) for k in ('name', 'says', 'c', 'light', 'need', 'fg', 'bg', 'page', 'state')} for f in p['found'][:20]])
        print(json.dumps(dict(url=state['url'], dark=how, pages=[r['label'] for r in results], not_seen=x['blind'], problems=[slim(p) for p in sure], unsure=[slim(p) for p in maybe], fixed=[hints.title(p)[0] for p in diff['fixed']] if diff else None, light_changed=diff['light'] if diff else None, picture=x['sheet'] and hints.shown(x['sheet']), before_after=x['page'] and hints.shown(x['page'])), indent=1))
        return done
    names = [r['label'] for r in results]
    print(f'Opened {hints.many(len(names), "page")} in the light and in the dark, in {x["seconds"]:.0f} s: {", ".join(names[:12])}')
    opened = list(dict.fromkeys(o['label'] for r in results for o in r['light']['popups']))
    if opened: print(f'Also opened what is behind {", ".join(hints.quote(o, 30) for o in opened[:8])}' + (f' and {len(opened) - 8} more' if len(opened) > 8 else '') + '.')
    print(f'{hints.ways(how)[0].upper()}{hints.ways(how)[1:]}.')
    if (how.get('also') or {}).get('works'): print(f'The button {hints.quote(how["also"]["label"], 40)} was pressed too. It works' + (', and the choice is still there when the page is opened again.' if how['also']['remembers'] else '.'))
    how_written, tip = hints.style(project, how)
    print(f'The colours here are written in: {how_written}.' + (f' Mind: {tip}.' if tip else ''))
    if diff:
        n = len(diff['fixed']) + len(diff['still'])
        print(f'\nCompared with {x["before"]["when"]}: {len(diff["fixed"])} fixed, {len(diff["still"])} left, {len(diff["new"])} new.')
        if diff['unseen']: print(f'{hints.many(len(diff["unseen"]), "problem")} could not be checked, because it was not seen this time.')
        gone = [p for p in diff['fixed'] if p.get('gone')]
        if gone: print(f'{len(gone)} of them only because the element is no longer there: {", ".join(hints.quote(p["found"][0]["says"] or p["found"][0]["name"], 30) for p in gone[:4])}. Is that meant so?')
        if diff['light']:
            print(f'The LIGHT theme looks different in {hints.many(len(diff["light"]), "place")}. Put it back, unless it was meant:')
            for t in diff['light'][:6]: print(f'  <{t["name"]}> {hints.quote(t["says"], 30)} on {t["page"]}: {t["what"]} {t["a"]} -> {t["b"]}' + (' (hard to read now)' if t['worse'] else ''))
        else: print('The light theme looks the same as before.')
    if how['kind'] == 'none': none_yet(project, results, facts)
    most = 99 if a.all else 25
    if sure and how['kind'] != 'none':
        print(f'\n{hints.many(len(sure), "thing")} to fix' + (', the worst first' if len(sure) > 1 else '') + ':')
        for n, p in enumerate(sure[:most], 1): print('\n'.join(hints.lines(p, n, project, facts, how, new=bool(diff) and p in diff['new'])))
        if len(sure) > most: print(f'    and {len(sure) - most} more. See all of them with --all')
    if maybe:
        print(f'\nNot sure, look at {"it" if len(maybe) == 1 else "them"} yourself:')
        for n, p in enumerate(maybe[:99 if a.all else 8], len(sure) + 1): print('\n'.join(hints.lines(p, n, project, facts, how)[:4]))
        if len(maybe) > 8 and not a.all: print(f'    and {len(maybe) - 8} more with --all')
    alone = [y for r in results for y in r['dark']['alone']]
    def those(what): return list(dict.fromkeys(hints.quote(y[1] or f'<{y[2]}>', 24) for y in alone if y[0] == what))
    faint, off = those('faint'), those('disabled')
    some = lambda x: ' (' + ', '.join(x[:3]) + (', ...' if len(x) > 3 else '') + ')'
    if how['kind'] == 'none': faint = off = []
    calm = [hints.many(len(faint), 'text') + (' just as faint in the light theme, so that is not a fault of the dark' if how['kind'] != 'always' else ' that is faint') + some(faint)] if faint else []
    calm += [hints.many(len(off), 'disabled thing') + some(off)] if off else []
    calm += [f'{x["left"]} that you said are fine'] if x['left'] else []
    if calm: print('\nLeft alone: ' + '; '.join(calm) + '.')
    if x['failed']:
        real = {k: w for k, w in x['failed'].items() if 'nothing changes' not in w and 'leads to' not in w and 'not there' not in w}
        if real: print('Not opened: ' + '; '.join(f'{k} ({w[:80]})' for k, w in list(real.items())[:5]))
    if x['blind']: print(f'NOT SEEN: {"; ".join(x["blind"][:8])}. The browser gave no picture of it, so nothing is said about it. Look again when the computer is less busy, or open it yourself.')
    links = [p for p in x['rest'] if ' > ' not in p]  # the others are buttons, and have no address
    if x['rest']: print(f'Not looked at yet: {", ".join(x["rest"][:8])}' + (f' and {len(x["rest"]) - 8} more' if len(x['rest']) > 8 else '') + f'. To look at them as well: --most {-(-(x["tried"] + len(x["rest"])) // 10) * 10}' + (f'. Only at some: --pages {",".join(links[:3])}' if links else ''))
    kept = [s for s in dict.fromkeys(s for r in results for s in r['light']['unpressed']) if s not in opened]
    if kept: print(f'Not pressed, because it may start something: {", ".join(hints.quote(s, 30) for s in kept[:6])}. If one of them only opens something: --press {hints.quote(kept[0], 30)}')
    if x['blocked']: print(f'{hints.many(len(x["blocked"]), "request")} that could have changed data {"was" if len(x["blocked"]) == 1 else "were"} stopped while menus were opened.')
    first = results[0]['light']['facts']
    if first['password'] and first['fields'] < 7: print(f'\nThis is a sign-in page. To see what is behind it, let the user sign in once in a window of their own, and never ask for the password:\n  {hints.command("signin", state["url"])}')
    if a.quiet: return done
    again = hints.command('look', a.target or '.', *(['--phone'] if a.phone else []), *(['--project', a.project] if a.project != '.' else []))
    sheet = x['sheet'] and hints.shown(x['sheet'])
    if how['kind'] == 'none': print(hints.next_step(f'add the theme. Read {hints.shown(Path(__file__).resolve().parent.parent / "references/add-dark-mode.md")}, then look again', again))
    elif x['blind'] and not sure: print(hints.next_step('look again. Not everything was seen, so do not tell the user that it is done', again))
    elif sure:
        print(hints.next_step((f'open {sheet} (the numbers are the ones above), then ' if sheet else '') + 'mend the causes, first the ones that many things share, and look again. It compares with this visit', again))
    else:
        print(hints.next_step((f'open {sheet} and look at every page yourself. ' if sheet else '') + ('Then tell the user what was fixed, and give them ' + hints.shown(x['page']) + ' to open with a double click: they can drag between before and after' if x['page'] else 'Nothing was measured that cannot be seen. Tell the user so')))
        print('  Only colours are measured. Whether something is ugly, or in the wrong place, only the picture shows.')
        if not a.phone and x['page']: print(f'  On phones the layout may differ. To check that too: {again} --phone')
    if sheet: print('If you cannot see pictures, go by the list, and tell the user that nobody has looked at the result.')
    return done


def none_yet(project, results, facts):
    print('\nThere is no dark mode yet. These are the colours on the pages, and a value for each that works in the dark:')
    print(f'  {"variable":<16}{"light":<10}{"dark":<10}{"":<9}written in')
    for p in palette(results, project): print(f'  {p["name"]:<16}{p["light"]:<10}{p["dark"]:<10}{str(p["ratio"]) + ":1" if p["ratio"] else "":<9}{", ".join(p["files"]) or "-"}')
    rows = project.guess()
    files = {}
    for f, _, _ in rows: files[f] = files.get(f, 0) + 1
    fades = will_fade(results, project)
    if fades: print('Variables do not reach these. They need work of their own (see `Pictures and drawings` and `Charts` in fixes.md):'); print('\n'.join('  ' + s for s in fades))
    if files: print(f'Colours are written straight into {hints.many(len(files), "file")}: ' + ', '.join(f'{f} ({n})' for f, n in sorted(files.items(), key=lambda t: -t[1])[:8]))


def will_fade(results, project):
    """Pictures and drawings that will not be seen on a dark page, before there is one."""
    out, dark = {}, c.lum([24, 25, 28]) + .05
    for r in results:
        for t in r['light']['items']:
            if t['tag'] not in ('img', 'canvas', 'svg') or 'cells' not in t['m']: continue
            cells = list(zip(t['m']['cells'], t['m']['light']))
            clear, ink = [x for x in cells if x[0] < 1.08], [x for x in cells if x[0] >= 3]
            lost = [x for x in ink if (x[1] + .05) / dark < 3.2]
            if t['tag'] == 'img' and '.svg' in t.get('src', '')[-60:]: lost = ink = [0] * len(cells) if project.dark_drawing(t['src']) else []
            name = t.get('src', '').split('?')[0].rsplit('/', 1)[-1] if t['tag'] == 'img' and not t.get('src', '').startswith('data:') else ''
            at = project.element(dict(cls=t['cls'], text='', id='', tag=t['tag'], aria=t['says'] if t['tag'] != 'canvas' else '')) if not name else None
            what = hints.quote(name) if name else f'<{t["name"]}>' + (f' ({at[0]})' if at and at[0] else f' on {r["label"]}')
            if t['tag'] == 'canvas': out.setdefault(what, f'{what}: drawn by a script, so it has to be drawn again in other colours')
            elif t['tag'] == 'img' and len(clear) > len(cells) * .2 and ink and len(lost) >= max(2, len(ink) * .12): out.setdefault(what, f'{what}: a picture with dark lines on a clear ground')
    return list(out.values())[:8]


def only_code(project, why, a):
    """There is no browser. Say so, and read the code instead."""
    rows = project.guess()
    print(f'NOT SEEN: {why}.\nNobody has opened the pages. This is only what the code looks like, line by line, so some of it will be fine and some is missing:')
    both = '\n'.join(project.text.values())
    if not re.search(r'color-scheme', both): print('  no `color-scheme` anywhere: scrollbars and fields will stay light')
    if not re.search(r'prefers-color-scheme|dark', both): print('  no sign of a dark theme')
    for f, n, what in rows[:40]: print(f'  {f}:{n}   {what}')
    if len(rows) > 40: print(f'  and {len(rows) - 40} more')
    if not rows: print('  no colours without a dark twin were found')
    print('\nTell the user that nobody has looked at the pages.')
    return 3


# ---------------------------------------------------------------- behind a sign-in

def session_file(project):
    import hashlib
    return Path(tempfile.gettempdir()) / f'owlight-session-{hashlib.sha1(str(project.root).encode()).hexdigest()[:10]}.json'


def saved_session(project):
    try: return json.loads(session_file(project).read_text(encoding='utf-8'))
    except (OSError, ValueError): return None


def signin(a):
    """The user signs in by hand, in a window of their own. Only the session is kept, never the password."""
    if not visit.local(a.target) and not a.not_local: return stop(f'{a.target} is not on this computer.')
    project = source.Project(a.project)
    try: b = Browser(visible=not os.environ.get('OWLIGHT_TEST'), url='about:blank')
    except NotSeen as e: return stop(f'NOT SEEN: {e}', code=3)
    with b:
        from browser import Tab
        t = Tab(b)
        t.ask('Emulation.clearDeviceMetricsOverride')
        t.open(a.target)
        print('A window is open. Sign in there. This goes on by itself as soon as the sign-in page is gone.', flush=True)
        until = time.time() + 600
        while time.time() < until:
            try:
                t.listen(1)
                if t.js('document.readyState==="complete"&&!document.querySelector("input[type=password]")&&document.body.innerText.trim().length>20'):
                    t.settle()
                    if t.js('!document.querySelector("input[type=password]")'): break
            except Gone:
                return stop('The window was closed before anybody signed in.', code=1)
        else: return stop('Nobody signed in within ten minutes.', code=1)
        keep = dict(cookies=[{k: v for k, v in x.items() if k in ('name', 'value', 'domain', 'path', 'secure', 'httpOnly', 'sameSite', 'expires')} for x in t.ask('Network.getCookies')['cookies']],
                    storage={t.js('location.origin'): t.js('({local:Object.entries(localStorage),session:Object.entries(sessionStorage)})')})
    path = session_file(project)
    path.touch(mode=0o600)
    os.chmod(path, 0o600)
    path.write_text(json.dumps(keep), encoding='utf-8')
    print(f'Signed in. The session (not the password) is kept in the temporary folder until you say: {hints.command("forget")}' + hints.next_step('look again', hints.command('look', a.target)))
    return 0


def forget(a):
    project = source.Project(a.project)
    path = session_file(project)
    if path.exists(): path.unlink(); print('The session is deleted.')
    else: print('There is no session to delete.')
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog='owlight.py', description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument('--version', action='version', version=VERSION)
    sub = ap.add_subparsers(dest='do', metavar='look | signin | forget')
    p = sub.add_parser('look', help='find what is wrong, or check again')
    p.add_argument('target', nargs='?', help='the local address of the running app, or a folder or a file with plain HTML')
    p.add_argument('--project', default='.', help='the folder of the code (default: here)')
    p.add_argument('--pages', help='only these pages: /,/settings,/orders/3')
    p.add_argument('--most', type=int, help='how many pages at most (default 12, and the next time the same ones)')
    p.add_argument('--press', help='also press the button with these words, to see what it opens')
    p.add_argument('--dark', help='how the app becomes dark, if it was not found: click:Words | class:dark | attr:data-theme=dark | system')
    p.add_argument('--phone', action='store_true', help='on the screen of a phone')
    p.add_argument('--leave', help='numbers from the last list that are meant to be so: 3,7')
    p.add_argument('--fresh', action='store_true', help='forget the first visit and begin again')
    p.add_argument('--all', action='store_true', help='print everything')
    p.add_argument('--quiet', action='store_true', help='no next step')
    p.add_argument('--json', action='store_true', help='for programs')
    p.add_argument('--not-local', action='store_true', help='allow an address that is not on this computer')
    p.add_argument('--workers', type=int, default=max(1, min(3, (os.cpu_count() or 2) // 2)), help=argparse.SUPPRESS)
    p = sub.add_parser('signin', help='let the user sign in by hand, once')
    p.add_argument('target'); p.add_argument('--project', default='.'); p.add_argument('--not-local', action='store_true')
    p = sub.add_parser('forget', help='delete the session of signin')
    p.add_argument('--project', default='.')
    a = ap.parse_args(argv)
    hints.plain_output()
    if not a.do: ap.print_help(); return 2
    if not Path(a.project).is_dir(): return stop(f'There is no folder {a.project}.')
    try: return dict(look=look, signin=signin, forget=forget)[a.do](a)
    except (Gone, OSError) as e: return stop(f'It stopped: {e}', 'If this happens again, run it with --pages and one page only, and tell the user.')
    except KeyboardInterrupt: return stop('Stopped.')


if __name__ == '__main__': sys.exit(main())
