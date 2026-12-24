"""Colours: how well two of them can be told apart, and which one would work."""
import re


def lum(c):
    v = [(x / 255) / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c[:3]]
    return .2126 * v[0] + .7152 * v[1] + .0722 * v[2]


def ratio(a, b):
    a, b = lum(a), lum(b)
    return (max(a, b) + .05) / (min(a, b) + .05)


def far(a, b): return sum(abs(x - y) for x, y in zip(a[:3], b[:3]))
def grey(c): return max(c[:3]) - min(c[:3]) <= 36
def over(c, bg): return [round(c[i] * (c[3] if len(c) > 3 else 1) + bg[i] * (1 - (c[3] if len(c) > 3 else 1))) for i in range(3)]


def hexa(c):
    out = '#%02x%02x%02x' % tuple(max(0, min(255, round(v))) for v in c[:3])
    return out + (f' at {c[3]:.0%}' if len(c) > 3 and c[3] < .995 else '')


def parse(s):
    """#abc, #aabbcc, rgb() or a name that everybody uses. None if it is something else."""
    s = s.strip().lower()
    if s in ('white', 'black'): return [255] * 3 if s == 'white' else [0] * 3
    m = re.fullmatch(r'#([0-9a-f]{3,4}|[0-9a-f]{6}|[0-9a-f]{8})', s)
    if m:
        h = m[1] if len(m[1]) > 4 else ''.join(x * 2 for x in m[1])
        return [int(h[i:i + 2], 16) for i in (0, 2, 4)]
    m = re.fullmatch(r'rgba?\(\s*([\d.]+)[ ,]+([\d.]+)[ ,]+([\d.]+).*\)', s)
    return [round(float(v)) for v in m.groups()] if m else None


# ---------------------------------------------------------------- the same hue, lighter or darker (OKLCH)

def oklab(c):
    r, g, b = [(x / 255) / 12.92 if x / 255 <= .04045 else ((x / 255 + .055) / 1.055) ** 2.4 for x in c[:3]]
    l, m, s = [max(0, v) ** (1 / 3) for v in (.4122214708 * r + .5363325363 * g + .0514459929 * b, .2119034982 * r + .6806995451 * g + .1073969566 * b, .0883024619 * r + .2817188376 * g + .6299787005 * b)]
    return .2104542553 * l + .793617785 * m - .0040720468 * s, 1.9779984951 * l - 2.428592205 * m + .4505937099 * s, .0259040371 * l + .7827717662 * m - .808675766 * s


def from_oklab(L, a, b):
    l, m, s = (L + .3963377774 * a + .2158037573 * b) ** 3, (L - .1055613458 * a - .0638541728 * b) ** 3, (L - .0894841775 * a - 1.291485548 * b) ** 3
    v = (4.0767416621 * l - 3.3077115913 * m + .2309699292 * s, -1.2684380046 * l + 2.6097574011 * m - .3413193965 * s, -.0041960863 * l - .7034186147 * m + 1.707614701 * s)
    return [255 * (12.92 * x if x <= .0031308 else 1.055 * max(0, x) ** (1 / 2.4) - .055) for x in v]


def at_light(c, L):
    """The same hue at another lightness, with as much of its colour as a screen can show."""
    _, a, b = oklab(c)
    k = 1.0
    while k > 0:
        out = from_oklab(L, a * k, b * k)
        if all(-.8 <= v <= 255.8 for v in out): break
        k -= .05
    return [max(0, min(255, round(v))) for v in out]


def mend(fg, bg, need):
    """The nearest colour of the same hue that can be read on bg."""
    if ratio(fg, bg) >= need: return [round(v) for v in fg[:3]]
    start = oklab(fg)[0]
    lighter = lum(bg) < .18
    for way in (lighter, not lighter):
        for n in range(1, 101):
            L = start + (1 - start) * n / 100 if way else start * (1 - n / 100)
            c = at_light(fg, L)
            if ratio(c, bg) >= need + .05: return c
    return [255, 255, 255] if lighter else [0, 0, 0]


def quiet(line, bg, light):
    """The same line on a dark ground, about as strong as it was in the light."""
    want = min(2, max(1.35, light * 1.1))  # a little more: thin and dark is harder to see
    start = oklab(bg)[0]
    for n in range(1, 101):
        x = at_light(line, start + (1 - start) * n / 100)
        if ratio(x, bg) >= want: return x
    return [round(v) for v in line[:3]]


def dark_twin(c, role, page):
    """What a colour of the light theme becomes in the dark: by what it is used for, not by turning it around."""
    L, a, b = oklab(c)
    if role == 'surface':
        if L <= .55: return c[:3]
        least = oklab(page)[0] + (.05 if L > .994 else .035) if page else 0  # never darker than the page it lies on
        return at_light(c, max(least, .235 if L > .994 else .165 + max(0, L - .88) * .3))  # nearer to white means nearer to the reader, so a little lighter here
    if role == 'line': return at_light(c, .335 + max(0, .95 - L) * .7)
    need = max(4.6, min(ratio(c, [255, 255, 255]), 13.5))
    return mend(c, page, need) if ratio(c, page) < need else c[:3]


# ---------------------------------------------------------------- Tailwind: which step goes with which in the dark

STEPS = ('50', '100', '200', '300', '400', '500', '600', '700', '800', '900', '950')
TEXT = {'950': '50', '900': '100', '800': '200', '700': '300', '600': '400', '500': '400', '400': '400', '300': '600', 'black': 'white'}
BACK = {'white': '900', '50': '900', '100': '800', '200': '700', '300': '600'}
LINE = {'50': '900', '100': '800', '200': '800', '300': '700', 'black': 'white', 'white': '800'}


def tailwind(cls, grey_name='gray'):
    """bg-white -> dark:bg-gray-900. None if it is no colour, or one that may stay."""
    m = re.fullmatch(r'((?:[\w-]+:)*)(text|bg|border|divide|ring|placeholder|fill|stroke|from|via|to|outline)-(?:([trblxy])-)?(white|black|(?:([a-z]+)-(\d{2,3})))(/\d+)?', cls)
    if not m or 'dark:' in m[1]: return None
    pre, kind, side, whole, hue, step, _ = m.groups()
    table = BACK if kind in ('bg', 'from', 'via', 'to') else TEXT if kind in ('text', 'placeholder', 'fill', 'stroke') else LINE
    new = table.get(step or whole)
    if not new or new == step: return None
    if hue and hue not in ('gray', 'slate', 'zinc', 'neutral', 'stone') and table is BACK: return f'dark:{pre}{kind}-{hue}-950' if step in ('50', '100') else None
    name = new if new in ('white', 'black') else f'{hue or grey_name}-{new}'
    return f'dark:{pre}{kind}-{side + "-" if side else ""}{name}'


def dark_step(cls):
    """dark:border-gray-950 -> dark:border-gray-800: a dark class that goes too far."""
    m = re.fullmatch(r'(dark:(?:[\w-]+:)*(text|bg|border|divide|ring|fill|stroke|placeholder)-(?:[trblxy]-)?[a-z]+-)(\d{2,3})', cls)
    if not m: return None
    new = dict(text='400', fill='400', stroke='400', placeholder='400', bg='800').get(m[2], '800')
    return m[1] + (new if new != m[3] else {'400': '300', '800': '700'}[new])
