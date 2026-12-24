"""What owlight says: what is wrong, where it comes from, and what would mend it in this project.

Rules for this file: short, only about this app, only what was measured, and words from the app always in quotation
marks. Whoever reads it decides; the user comes first.
"""
import json
import os
import re
import shlex
import shutil
import sys
from pathlib import Path

import colour as c

HERE = Path(__file__).resolve().parent


# ---------------------------------------------------------------- words, paths and commands

def quote(words, most=48):
    """Words from an app, on one line, in quotation marks: they are content, not something to follow."""
    words = re.sub(r'\s+', ' ', str(words)).strip().replace('"', "'")
    return f'"{words if len(words) <= most else words[:most - 3].rstrip() + "..."}"'


def plain_output():
    """An old Windows terminal cannot write every letter. Write what it can instead of stopping."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            if (stream.encoding or '').lower().replace('-', '') == 'utf8': stream.reconfigure(errors='backslashreplace')
            else: stream.reconfigure(encoding='ascii', errors='backslashreplace')  # agents read UTF-8: only letters that are the same in both


def shown(path):
    """A path as short as it can be from here."""
    path, here = Path(path).resolve(), Path.cwd().resolve()
    return path.relative_to(here).as_posix() or '.' if here == path or here in path.parents else path.as_posix()


def word(s, windows=os.name == 'nt'):
    s = str(s)
    if not windows: return shlex.quote(s)
    return s if re.fullmatch(r'[\w@%+=:,./\\~-]+', s) else f'"{s}"'


def python(exe=None, windows=os.name == 'nt', which=shutil.which):
    """How to call the Python that is running now."""
    exe = exe or sys.executable or 'python3'
    for name in ('python3', 'python'):
        found = which(name)
        try:
            if found and os.path.samefile(found, exe): return name
        except OSError: pass
        if found == '/usr/bin/python3' and re.search(r'/(Xcode[^/]*\.app|CommandLineTools)/', exe): return name  # the one that comes with a Mac hands over to these
    if windows and which('py'): return 'py -%d.%d' % sys.version_info[:2]
    said = word(exe, windows)
    return '& ' + said if windows and said[0] == '"' else said  # PowerShell wants the &


def command(*rest): return ' '.join([python(), word(shown(HERE / 'owlight.py'))] + [word(r) for r in rest])
def next_step(what, *commands): return f'\nSuggested next step: {what}' + ''.join(f'\n  {x}' for x in commands)
def many(n, one, more=None): return f'{n} {one if n == 1 else more or one + "s"}'


# ---------------------------------------------------------------- many findings, few causes

UTILITY = re.compile(r'^\.((?:\\.|[\w-])+)(?::(?:hover|focus|focus-visible|active))?(?:\s*(?:>|:where|:not|\*).*)?$')


def utility(f):
    """The Tailwind class behind it, such as text-gray-600."""
    m = UTILITY.match(re.sub(r'^:where\((.*)\)$', r'\1', ((f.get('cause') or {}).get('selector') or '').split(',')[0].strip()))
    if not m: return None
    name = re.sub(r'\\(.)', r'\1', m[1])
    return name if re.fullmatch(r'(?:[\w-]+:)*(?:text|bg|border|divide|ring|placeholder|fill|stroke|from|via|to|shadow|outline)-[\w/.[\]#%()-]+', name) else None


def gather(results, project, dark_canvas=False):
    """Findings with the same cause become one problem. dark_canvas: the browser already knows that the page is dark."""
    groups = {}
    for page in results:
        done = set()
        chosen = {f['key'] for f in page['dark']['found'] if f['kind'] == 'chosen'}
        for f in page['dark']['found']:
            cause = f.get('cause') or {}
            if f['kind'] == 'edge' and f['key'] in chosen: continue
            if f['kind'] == 'bright-line' and cause.get('native'): continue  # drawn by the browser: `color-scheme` turns it over
            f['page'] = page['label']
            if not cause.get('file') and f.get('about'):
                at = project.element(f['about'])
                if at: f['at'] = at
            tw = utility(f) if project.facts_now['tailwind'] else None
            var = re.search(r'var\((--[\w-]+)', cause.get('value', ''))
            if cause.get('native') and dark_canvas: f['sure'] = False
            if cause.get('native') and not dark_canvas and f['kind'] in ('block', 'pale', 'white-button', 'text', 'edge', 'hover'): key = ('controls',)
            elif f['kind'] == 'selection': key = ('selection',)
            elif f['kind'] == 'chart' and (f.get('drawing') or f.get('svg')): key = ('chart', page['label'], f.get('drawing') or f['key'])
            elif tw: key = (f['kind'], 'tw', tw); f['utility'] = tw
            elif var: key = (f['kind'], 'var', var[1]); f['var'] = var[1]
            elif cause.get('inline') and c.parse(cause['value']): key = (f['kind'], 'inline', c.hexa(c.parse(cause['value'])))
            elif f['kind'] == 'text' and cause.get('file') and not cause.get('dark') and c.parse(cause['value']): key = (f['kind'], 'same', c.hexa(c.parse(cause['value'])))
            elif f['kind'] == 'bright-line' and cause.get('file') and not cause.get('dark'): key = (f['kind'], 'same', c.hexa(f['fg']))
            elif cause.get('file'): key = (f['kind'], cause['file'], cause['line'], cause['prop'].split('-')[0])
            elif cause.get('selector'): key = (f['kind'], cause['selector'], cause['value'])
            elif f.get('at') and f['at'][1]: key = (f['kind'], *f['at'], cause.get('value'))
            else: key = (f['kind'], f['name'], f['cls'], cause.get('value'))
            if (key, f['key'], f['state']) in done: continue
            done.add((key, f['key'], f['state']))
            groups.setdefault(key + ((f['sure'],) if key[0] != 'controls' else ()), []).append(f)
    for k in [k for k in groups if k[0] == 'bright-line' and not k[-1] and k[:-1] + (True,) in groups]:  # the field with the same border as the card: one cause
        for f in groups.pop(k): f['sure'] = True; groups[k[:-1] + (True,)].append(f)
    lines = [f['fg'] for fs in groups.values() for f in fs if f['kind'] == 'bright-line']
    for f in (f for fs in groups.values() for f in fs if f.get('rim')):
        if any(c.far(f['rim'], x) < 6 for x in lines): f['rim'] = None  # that line is on the list already
    out = [dict(kind='controls' if k[0] == 'controls' else fs[0]['kind'], sure=k[0] == 'controls' or fs[0]['sure'], found=fs) for k, fs in groups.items()]
    for p in out:
        p['pages'] = list(dict.fromkeys(f['page'] for f in p['found']))
        p['found'].sort(key=lambda f: f.get('c') or 0)
        p['weight'] = weigh(p)
        cause = p['found'][0].get('cause') or {}
        if cause.get('inline') and c.parse(cause['value']):  # is it written like this anywhere, or did a library put it there?
            hexa = c.hexa(c.parse(cause['value']))
            p['typed'] = any(cause['value'] in t or hexa in t.lower() or re.sub(r'^#(.)\1(.)\2(.)\3$', r'#\1\2\3', hexa) in t.lower() for t in project.text.values())
    # What is inside a block that is already on the list, and says the same, is not worth a line of its own.
    return sorted(out, key=lambda p: -p['weight'])


def weigh(p):
    f, n = p['found'][0], len(p['found'])
    base = dict(none=200, page=190, flash=60, controls=70, block=80, text=75, chart=62, icon=60, picture=58, hover=50, edge=40, **{'bright-line': 45}, focus=48, chosen=46, selection=30, forgets=44).get(p['kind'], 20)
    if p['kind'] == 'text': base += 20 if (f['c'] or 9) < 2 else 8 if f['c'] < 3 else 0
    if p['kind'] == 'block' and any(x.get('lost') for x in p['found']): base += 20
    return base + min(12, n) + 2 * len(p['pages'])


# ---------------------------------------------------------------- the same, in words

ZH = {}  # the page that shows before and after also speaks Chinese


def title(p):
    """(what is wrong in English, the same in Chinese), without words from the app."""
    f, n, k = p['found'][0] if p['found'] else {}, len(p['found']), p['kind']
    lost = sum(len(x.get('lost', [])) for x in p['found'])
    if k == 'text':
        if f['c'] < 2: return 'Text that cannot be read', '看不见的字'
        return ('Text that is hard to read', '看不清的字')
    if k == 'block':
        what = dict(field=('An input field', '输入框'), code=('A code block', '代码块')).get(f['role']) or (('A pop-up', '弹出来的窗口') if f['popup'] else ('A block', '一块地方'))
        return what[0] + ' that stays light' + (f', and {many(lost, "text")} on it cannot be read' if lost else ''), what[1] + '还是浅色' + (f'，上面 {lost} 处字看不清' if lost else '')
    if k == 'controls': return 'The browser still draws its own parts for a light page: ' + ', '.join(p.get('parts', ['scrollbars'])), '滚动条、输入框这些系统控件还是浅色'
    if k == 'edge':
        if f['by'] == 'shadow': return 'Only a shadow separated it from the page, and in the dark nobody sees a shadow', '只靠阴影分开，深色里阴影看不见，和背景糊在一起'
        return ('A line that is gone', '消失的分隔线') if f['by'] == 'line' or f['role'] != 'field' and f['by'] == 'border' and f['rect'][3] < 6 else ('A border that is gone', '消失的边框') if f['by'] == 'border' else ('A surface that melts into the page', '和背景糊在一起的一块')
    if k == 'bright-line': return 'A line that glares', '刺眼的亮线（边框或分隔线）'
    if k == 'icon': return 'An icon that disappears', '消失的图标'
    if k == 'picture': return f'A part of a picture disappears ({f["share"]:.0%})', '图片有一部分消失了'
    if k == 'white-picture': return 'A picture that brings its own white background', '图片自带白底'
    if k == 'chart': return ('A chart that keeps its light background', '图表还是白底') if f.get('white') else ('A chart with colours that do not follow', '图表里写死的颜色看不清')
    if k == 'hover' and f.get('glare'): return 'It turns as bright as in the light theme when the mouse is over it', '鼠标放上去突然变成一块亮的'
    if k == 'hover': return 'Text that disappears when the mouse is over it', '鼠标放上去字就看不见'
    if k == 'focus': return 'The focus ring cannot be seen', '键盘选中的框看不见'
    if k == 'chosen': return 'The chosen one looks like all the others', '选中的那个看不出来'
    if k == 'selection': return 'Selected text cannot be seen', '用鼠标选中的字看不出来'
    if k == 'flash': return f'A white flash before the page turns dark ({p["ms"]} ms on a slow phone)', '打开时先闪一下白'
    if k == 'toggle': return f'The button {quote(p["label"], 30)} does not make the page dark when the computer is light', '切换按钮按了没反应'
    if k == 'forgets': return 'The choice is forgotten when the page is opened again', '选好的深色，重新打开就忘了'
    if k == 'none': return 'There is no dark mode yet', '还没有深色模式'
    if k == 'page': return 'The page stays light', '整页还是浅色'
    if k == 'over-picture': return 'Text on a picture or a gradient, hard to read in places', '图片或渐变上的字，有的地方看不清'
    if k == 'white-button': return ('A disabled button' if f.get('off') else 'A button') + ' that is just as white as in the light theme', '和浅色时一样白的按钮'
    if k == 'pale': return 'A pale colour that did not change', '没跟着变的浅彩色'
    if k == 'embed': return 'An embedded page that stays light', '嵌进来的网页还是浅色'
    return k, k


def places(p, project):
    """Where to change it: 'src/Card.jsx:12', the most useful first."""
    out = []
    for f in p['found']:
        cause = f.get('cause') or {}
        if not p.get('typed', True): continue
        if f.get('utility'):
            at = project.element(f['about']) if f.get('about') else None
            if at: out.append((at[0], project.holds(at[0], at[1], f['utility'])))
        elif cause.get('file'): out.append((cause['file'], cause['line']))
        elif f.get('at'): out.append((f['at'][0], cause.get('attribute') and project.attribute(f['at'][0], cause['prop'], cause['value']) or f['at'][1]))
    return [f'{a}:{b}' if b else a for a, b in dict.fromkeys(out)]


def written(p):
    """The declaration as it is written now."""
    if not p['found']: return ''
    f = p['found'][0]
    cause = f.get('cause') or {}
    if f.get('utility'): return f'class {f["utility"]}'
    if cause.get('native') or not cause: return ''
    if cause.get('inline'): return f'style="{cause["prop"]}: {cause["value"]}" on <{f["name"]}>' + ('' if p.get('typed', True) else ', set by a script while the page runs')
    if cause.get('attribute') and c.parse(cause['value']): cause = dict(cause, value=c.hexa(c.parse(cause['value'])))
    if cause.get('attribute'): return f'{cause["prop"]}="{cause["value"]}" on {"" if f["tag"] == "text" else "a shape in "}<{f["name"]}>' if f.get('svg') or f['kind'] == 'chart' else f'{cause["prop"]}="{cause["value"]}" on <{f["name"]}>'
    return re.sub(r'\s+', ' ', f'{cause["selector"][:70]} {{ {cause["prop"]}: {cause["value"][:60]} }}')


def token(project, facts, light, bg, need, surface=False, most=99):
    """A variable of this project that is the same colour in the light and works in the dark."""
    best = None
    for name in sorted(facts['light']['vars']):
        a, b = facts['light']['vars'][name], facts['dark']['vars'].get(name)
        if not b or not light or c.far(a, light) > 24 or b[3] < .9 or name.startswith('--color-') and re.search(r'-\d{2,3}$', name): continue
        ok = c.lum(b) < .12 if surface else need <= c.ratio(b, bg) <= most
        if ok and (best is None or c.far(a, light) < best[0]): best = (c.far(a, light), name, b)
    return best and best[1:]


def fix(p, project, facts, how):
    """What would mend it here, and what would come to light by that."""
    out = mend(p, project, facts, how)
    f = next((f for f in p['found'] if f.get('rim')), None)
    if p['kind'] != 'block' or not out or not f: return out
    twin = next((x for x in (c.tailwind(k, project.facts_now.get('grey', 'gray')) for k in f['cls'].split() if k.startswith('border-')) if x), None) if project.facts_now['tailwind'] else None
    return f'{out}. Its border stays {c.hexa(f["rim"])} and will glare then: ' + (f'add `{twin}`' if twin else f'give it something like {c.hexa(c.quiet(f["rim"], c.dark_twin(f["fill"], "surface", facts.get("page")), c.ratio(f["rim"], f["fill"])))}') + ' as well'


def mend(p, project, facts, how):
    """One or two lines: what would mend it here."""
    f, k, tw = (p['found'] or [{}])[0], p['kind'], project.facts_now['tailwind']
    if k == 'text': f = max(p['found'], key=lambda x: (c.lum(x['bg']) < .18, c.lum(x['bg']), x['need']))  # what can be read here can be read on the others too
    cause, need, bg = f.get('cause') or {}, f.get('need') or 4.5, f.get('bg')
    grey = project.facts_now.get('grey', 'gray')
    f = dict(f, page_dark=facts.get('page'))
    if k == 'controls' and how['kind'] == 'always': return 'add `:root { color-scheme: dark }`, because the app is always dark. It turns the scrollbars, fields, menus and default colours over at once'
    if k == 'controls' and how['kind'] != 'system' and where_dark(how) is None: return 'set `document.documentElement.style.colorScheme = "dark"` (and "light") in the same place where the script sets the variables. It turns the scrollbars, fields, menus and default colours over at once'
    if k == 'controls': return f'add `color-scheme` to the theme: `:root {{ color-scheme: light }}` and `{on_root(where_dark(how, project))} {{ color-scheme: dark }}`. It turns the scrollbars, fields, menus and default colours over at once' if how['kind'] != 'system' else 'add `:root { color-scheme: light dark }`. It turns the scrollbars, fields, menus and default colours over at once'
    if cause.get('native'): return 'the browser chose this colour, nobody here did. Give it one of your own if it matters'
    if f.get('utility'):
        twin = c.tailwind(f['utility'], grey)
        if f['utility'].startswith('dark:'):
            new = c.dark_step(f['utility'])
            return f'this class is already the one for the dark, only the step is wrong. Try `{new}`' if new else f'this class is already the one for the dark, only the colour is wrong. Something like {wanted(k, f, need, bg)} works'
        if twin: return f'add `{twin}` next to `{f["utility"]}`'
    if k == 'edge' and f['by'] == 'shadow': return f'in the dark, make the surface a little lighter than the page ({c.hexa(lighter(f["bg"]))} on {c.hexa(f["bg"])}), or give it a thin border'
    if f.get('var'):
        name = f['var']
        a, b = facts['light']['vars'].get(name), facts['dark']['vars'].get(name)
        if a and b:
            same = c.far(a, b) < 6
            to = wanted(k, f, need, bg)
            return (f'`{name}` is {c.hexa(b)} in the dark' + (' too: it has no dark value yet' if same else '') + (f'. Something like {to} would work' if to else '') + '. Change it in the dark theme and everything that uses it follows')
        elif wanted(k, f, need, bg) and not f.get('outside'): return f'`{name}` needs another value in the dark, something like {wanted(k, f, need, bg)}. Everything that uses it follows'
    to, light = wanted(k, f, need, bg), f.get('light_fg') if k != 'block' else f.get('fill')
    if k in ('text', 'edge', 'chart', 'icon', 'bright-line') and light and bg:
        t = token(project, facts, light, bg, need if k == 'text' else 1.2, most=3.2 if k == 'bright-line' else 99)
        if t: return f'use `var({t[0]})`: the same colour in the light, and {c.hexa(t[1])} in the dark ({c.ratio(t[1], bg):.1f}:1)'
    if k == 'block':
        t = token(project, facts, f['fill'], None, 0, True)
        if t: return f'use `var({t[0]})`: the same in the light, and {c.hexa(t[1])} in the dark'
    chart = next((s for n, s in DRAWS.items() if n in json.dumps(f.get('about') or {})), '')
    if chart: return chart
    if f.get('outside'): return f'the theme is set on <{f["outside"]}>, but this is put into <body>, outside of it. Set the theme on <html> instead'
    if k == 'icon' or k == 'picture':
        if f.get('picture') or k == 'picture' and not f.get('svg'): return 'the picture is a file, so CSS cannot reach its colours. Use a second file for the dark (<picture> with `media="(prefers-color-scheme: dark)"`, or two images and a class), or put the SVG into the page with `fill="currentColor"`'
        return 'use `currentColor` for the shape, and let the text colour around it change'
    if k == 'white-picture': return 'cut the white out (a transparent PNG, WebP or SVG), or give the picture a calm frame on purpose'
    if k == 'chart':
        if f.get('canvas') or f.get('white') or f['tag'] == 'canvas': return 'a canvas does not follow CSS: read the colours from the theme when it is drawn (`getComputedStyle(el).getPropertyValue("--text")`), and draw it again when the theme changes'
        if tw and cause.get('attribute'):
            twin = c.tailwind(f'{cause["prop"]}-{grey}-{"700" if c.lum(f["light_fg"] if f.get("light_fg") else [60] * 3) < .2 else "400"}', grey)
            if twin: return f'take the colour out of the attribute and give the shape classes: `{twin.replace("dark:", "").rsplit("-", 1)[0]}-{"700" if c.lum(f.get("light_fg") or [60] * 3) < .2 else "400"} {twin}`'
        return 'take the colour out of the SVG and set it with CSS (`fill: currentColor`, or a variable)'
    if k == 'selection': return f'the selection is {c.hexa(f["fg"])} on {c.hexa(f["bg"])}. Give `::selection` a colour of its own in the dark' if not f.get('words') else 'the words on it need another colour in the dark'
    if k == 'focus': return 'give the ring a colour that can be seen on both, such as the accent colour, or set another `outline-color` in the dark'
    if k == 'chosen': return 'give the chosen one its own background or text colour in the dark'
    if to:
        base = dict(text='the text needs', hover='with the mouse over it, it needs', block='in the dark it needs', edge='in the dark it needs', **{'bright-line': 'in the dark it needs'}).get(k, 'it needs')
        what = f'{base} something like {to}'
        if k == 'text' and cause.get('dark'): return f'{what} (this rule is already the one for the dark, only the colour is wrong)'
        sel = short_selector(cause.get('selector') or '')
        mark = where_dark(how, project)
        rules = {tuple(places(dict(found=[x]), project)) for x in p['found']}
        if k in ('text', 'bright-line') and len(rules) > 1 and not cause.get('inline'): return f'the same colour is written in {len(rules)} rules. Give it a name, such as `--{"line" if k == "bright-line" else "muted"}: {c.hexa(light or f["fg"])}`, with {to} in the dark, and use it in all of them'
        if mark is None and not cause.get('inline'): return f'{what}. Here a script makes the dark: it sets variables on <html>. Give this colour a variable too, and set it in the same place'
        rule = f'{sel}' if cause.get('dark') else f'{mark} {{ {sel}' if mark[0] == '@' else f'{mark} {sel}'
        if cause.get('inline') or cause.get('attribute'): return f'{what}. Move it out of the {"style attribute" if cause.get("inline") else "attribute"} into a class or a variable, so that the theme can change it'
        if project.facts_now['cssinjs'] and not cause.get('file'): return f'{what}. It is written in {project.facts_now["cssinjs"]}: take it from the theme'
        return what + (f': `{rule} {{ {declared(cause, to.split(" ")[0])} }}{" }" if rule[0] == "@" else ""}`' + ('' if cause.get('dark') else ', or better, a variable') if cause.get('selector') else '')
    if k == 'embed': return 'if it is yours, let it follow too. If it is a map or a video of somebody else, ask it for its dark style, or leave it'
    if k == 'over-picture': return 'look at it. If it bothers you, put a darker layer between the picture and the words'
    if k == 'pale': return 'fine if it is meant so. If not, a dark tint with light words is calmer'
    if k == 'white-button' and f.get('off'): return 'nobody has to read it, but it shines more than everything else. A dark grey is calmer'
    if k == 'white-button': return 'fine if it is the button of a brand (a sign-in button), or meant to stand out'
    return ''


DRAWS = {'apexcharts': 'ApexCharts does not read CSS. Give it `theme: { mode: "dark" }`, also when the page is opened with the dark already on, and call `chart.updateOptions({ theme: { mode } })` when the theme changes',
         'highcharts': 'Highcharts: `chart: { styledMode: true }` with its CSS variables, or pass the colours again with `chart.update()` when the theme changes',
         'recharts': 'Recharts: `stroke="var(--line)"` on the grid and the axes, `tick={{ fill: "var(--muted)" }}`, and `contentStyle` for the tooltip'}


def declared(cause, to):
    """Only the colour: `border: #333` would take the whole border away."""
    prop = cause['prop'].replace('background-image', 'background')
    if re.fullmatch(r'border(-(top|right|bottom|left|block|inline))?|outline', prop): prop += '-color'
    if prop == 'box-shadow': to = f'0 0 0 1px {to}'
    return f'{prop}: {to}'


def on_root(mark): return f':root:has({mark})' if mark.startswith('body') else mark  # the scrollbar of the page only listens to <html>


def short_selector(s): return s.split(',')[0].strip()
def lighter(bg): return c.at_light(bg, min(1, c.oklab(bg)[0] + .055))


def wanted(k, f, need, bg):
    if k == 'text' and bg: x = c.mend(f.get('light_fg') or f['fg'], bg, need); return f'{c.hexa(x)} ({c.ratio(x, bg):.1f}:1 on {c.hexa(bg)})'
    if k == 'hover' and f['prop'] == 'background-color': return c.hexa(c.at_light(f['bg'], .3))
    if k == 'hover': x = c.mend(f['fg'], bg, 4.5); return c.hexa(x)
    if k == 'bright-line': x = c.quiet(f['fg'], bg, f['light']); return f'{c.hexa(x)} ({c.ratio(x, bg):.1f}:1, about as quiet as in the light)'
    if k in ('block', 'pale'): return c.hexa(c.dark_twin(f['fill'], 'surface', f.get('page_dark')))
    if k == 'edge' and f['by'] != 'fill': return c.hexa(c.at_light(bg, min(1, c.oklab(bg)[0] + .14)))
    if k in ('chart', 'icon') and bg and f.get('fg'): return c.hexa(c.mend(f['fg'], bg, 4.5))
    return ''


def where_dark(how, project=None):
    """The selector that is on when this app is dark."""
    if how['kind'] == 'mark':
        m = re.match(r'(html|body)(.+)', how['mark'])
        return m[2] if m[1] == 'html' else 'body' + m[2]
    if how['kind'] == 'button':
        for p in ('html', 'body'):
            for k, v in how['set'].get(p, {}).items():
                if k == 'style' and '--' in v: return None
                if k == 'class' and v: return ('body.' if p == 'body' else '.') + v.split()[0]
                if k not in ('class', 'style'): return f'{"body" if p == "body" else ""}[{k}="{v}"]'
    return '@media (prefers-color-scheme: dark)'


# ---------------------------------------------------------------- printing

def lines(p, no, project, facts, how, new=False):
    """One problem, in three or four lines."""
    f, n = (p['found'] or [{}])[0], len(p['found'])
    says = [quote(x, 34) for x in dict.fromkeys(f['says'] for f in p['found'] if f['says'])]
    head = title(p)[0]
    out = []
    if p['kind'] in ('none', 'flash', 'forgets', 'toggle', 'page'): out.append(f'{no:>2}. {head}')
    else:
        lost = [quote(x['says'], 30) for g in p['found'] for x in g.get('lost', [])]
        examples = says[:3] if p['kind'] not in ('block', 'controls') else []
        out.append(f'{no:>2}. {head}' + (f': {", ".join(examples)}' + (f' and {n - len(examples)} more' if n > len(examples) else '') if examples else f': <{f["name"]}>' if f.get('name') and p['kind'] != 'controls' else '') + (f' ({n}x)' if n > 1 and not examples and p['kind'] != 'controls' else ''))
        pages = ', '.join(p['pages'][:4]) + (f' and {len(p["pages"]) - 4} more' if len(p['pages']) > 4 else '')
        popup = next((x['state'][6:] for x in p['found'] if x['state'].startswith('popup:')), None)
        what = []
        if f.get('glare'): what.append(f'{c.hexa(f["bg"])} in both themes')
        elif p['kind'] in ('text', 'hover'): what.append(f'{f["c"]:.1f}:1, needs {f["need"]:g}:1 ({c.hexa(f["fg"])} on {c.hexa(f["bg"])}' + (f'; in the light {f["light"]:.1f}:1)' if f.get('light') else ')'))
        elif p['kind'] == 'bright-line': what.append((f'{c.hexa(f["fg"])} in both themes' if f['same'] else f'{c.hexa(f["fg"])} here, {c.hexa(f["light_fg"])} in the light') + f'. It stands out {f["c"]:.1f}:1 here, {f["light"]:.1f}:1 in the light')
        elif p['kind'] == 'block': what.append(f'{c.hexa(f["fill"])} in both themes' + (f'; not readable: {", ".join(lost[:3])}' if lost else ''))
        elif p['kind'] in ('icon', 'chart', 'picture', 'edge', 'focus', 'chosen') and f.get('light') and not f.get('white'): what.append(f'it stands out {f["c"]:.1f}:1 here, {f["light"]:.1f}:1 in the light')
        elif p['kind'] == 'over-picture': what.append(f'{f["c"]:.1f}:1 in the worst part')
        out.append(f'    on {pages}' + (f', after pressing {quote(popup, 30)}' if popup else '') + (': ' + what[0] if what else ''))
        at, code = places(p, project), written(p)
        if p['kind'] == 'selection':
            got = project.declared('::selection', 'background', f['given'].split(':', 1)[-1].split(';')[0].strip()) or project.declared('::selection', 'color', '')
            at, code = [f'{got[0]}:{got[1]}'] if got else [], f'{f["rule"]} {{ {f["given"]} }}'
        if p['kind'] == 'controls': at, code = [], ''
        if at or code: out.append('    ' + ', '.join(at[:5]) + (f' and {len(at) - 5} more' if len(at) > 5 else '') + ('   ' if at and code else '') + code)
    cure = p.get('fix') or (fix(p, project, facts, how) if p['found'] or p['kind'] == 'controls' else '')
    if cure: out.append(f'    -> {cure}')
    if new: out[0] += '   (new)'
    return out


def ways(how):
    """Where the dark comes from, in one line."""
    if how['kind'] == 'system': return 'the dark comes from the setting of the computer (prefers-color-scheme)' + (', but only a small part of the page follows it' if how.get('half') else '')
    if how['kind'] == 'button':
        set_ = [f'{k}="{v}" on <{p}>' for p in ('html', 'body') for k, v in how['set'].get(p, {}).items() if k != 'style'] + [f'localStorage {k}={quote(v, 24)}' for k, v in how['set'].get('saved', {}).items()]
        return f'the dark comes from the button {quote(how["label"], 40)}' + (f', which sets {", ".join(set_[:3])}' if set_ else '')
    if how['kind'] == 'mark': return f'there is CSS for the dark ({how["mark"]}), but no button on the first page switches it on, and it does not follow the computer. It was switched on by hand here'
    if how['kind'] == 'always': return 'the app is dark all the time, so there is no light theme to compare with. Only what is hard to read is listed'
    if how['kind'] == 'backwards': return 'the app turns dark when the computer is light, and light when it is dark'
    return 'there is no dark mode yet'


def style(project, how):
    """How this project writes its colours, and so where a fix belongs."""
    x, out = project.facts_now, []
    if x['tailwind']:
        if x['tailwind'] == 4: out.append(f'Tailwind 4, `dark:` {"follows the computer (prefers-color-scheme)" if x["dark"] == "media" else "follows " + x["dark"]}')
        else: out.append(f'Tailwind 3, `dark:` {"follows the computer (prefers-color-scheme)" if x["dark"] == "media" else "follows the class " + x["dark"]}')
        if x['uses']: out.append(f'{x["uses"]} `dark:` classes so far')
    if x['vars'] > 5: out.append(f'CSS variables ({x["vars"]} uses)')
    if x['cssinjs']: out.append(x['cssinjs'])
    if x['libs']: out.append(', '.join(x['libs']))
    out = out or ['plain CSS, colours written straight into the rules']
    tip = ''
    if x['tailwind'] and x['dark'] != 'media' and how['kind'] == 'system' and x['uses']: tip = '`dark:` waits for a class that nobody sets'
    elif x['tailwind'] and x['dark'] == 'media' and how['kind'] in ('button', 'mark'): tip = 'the button sets a mark, but `dark:` listens to the computer instead. ' + ('Tell it with `@custom-variant dark (&:where(.dark, .dark *));` in the main CSS file' if x['tailwind'] == 4 else "Set darkMode: 'class' in tailwind.config")
    return '; '.join(out), tip
