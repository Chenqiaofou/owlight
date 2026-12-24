"""Find the line in the project that a colour on the screen comes from, and how this project writes its colours."""
import base64
import json
import os
import re
import urllib.parse
from pathlib import Path

STYLES = ('.css', '.scss', '.sass', '.less', '.styl', '.pcss')
VIEWS = ('.jsx', '.tsx', '.js', '.ts', '.mjs', '.vue', '.svelte', '.astro', '.html', '.htm', '.erb', '.php', '.twig', '.njk', '.hbs', '.ejs', '.jinja', '.j2', '.liquid', '.mdx', '.heex', '.razor', '.cshtml', '.pug')
AWAY = {'node_modules', 'dist', 'build', 'out', 'coverage', 'vendor', 'owlight', 'owlight-phone', '__pycache__', 'venv', 'target', 'bower_components', 'storybook-static', 'test-results', 'playwright-report'}


def flat(s): return re.sub(r'\s+', '', s).lower().replace('"', "'").replace('0.', '.')


class Project:
    def __init__(self, root):
        self.root, self.text = Path(root).resolve(), {}
        for folder, inside, files in os.walk(self.root):
            inside[:] = sorted(d for d in inside if d not in AWAY and not d.startswith('.'))
            for f in sorted(files):
                p = Path(folder) / f
                if p.suffix.lower() not in STYLES + VIEWS or f.endswith(('.min.js', '.min.css', '.d.ts')) or len(self.text) >= 5000: continue
                try:
                    if p.stat().st_size < 700_000: self.text[p.relative_to(self.root).as_posix()] = p.read_text(encoding='utf-8', errors='replace')
                except OSError: pass
        self.lines = {n: t.split('\n') for n, t in self.text.items()}
        self.maps = {}
        try: self.package = json.loads((self.root / 'package.json').read_text(encoding='utf-8'))
        except (OSError, ValueError): self.package = {}
        self.deps = {**(self.package.get('dependencies') or {}), **(self.package.get('devDependencies') or {})}

    # ------------------------------------------------------------ where a CSS declaration is written

    def named(self, address):
        """The file of this project behind an address or a path."""
        if not address: return None
        path = urllib.parse.unquote(urllib.parse.urlparse(address).path if '://' in address else address.split('?')[0]).replace('\\', '/')
        try:
            inside = Path(path).resolve().relative_to(self.root).as_posix()
            if inside in self.text: return inside
        except (ValueError, OSError): pass
        parts = [p for p in path.split('/') if p not in ('', '.', '..', '@fs')]
        if parts and '.' not in parts[-1]: parts.append('index.html')
        for n in range(len(parts)):
            tail = '/'.join(parts[n:])
            if tail in self.text: return tail
            found = [f for f in self.text if f.endswith('/' + tail)]
            if len(found) == 1: return found[0]
            if found and n == len(parts) - 1: return None
        return None

    def declared(self, selector, prop, value, hint=None, line=None):
        """'src/app.css:12' for a declaration, or None."""
        want, short = flat(value), prop.split('-')[0]
        if hint and line and hint in self.lines and 0 < line <= len(self.lines[hint]):
            near = flat(''.join(self.lines[hint][line - 1:line + 1]))
            if want[:24] in near and short in near: return hint, line
        last = [w for w in re.findall(r'[\w-]{2,}', re.sub(r':[\w-]+(\([^)]*\))?', '', selector or '').split(',')[0])][-2:]
        best, top = None, 0
        for name in ([hint] if hint in self.text else []) + [n for n in self.text if n != hint]:
            lines = self.lines[name]
            for i, row in enumerate(lines):
                if short not in row and re.sub(r'-(\w)', lambda m: m[1].upper(), prop) not in row: continue
                bare = flat(row)
                if want[:40] not in bare or not re.search(r'(^|[^\w-])(' + re.escape(prop) + '|' + short + r'(-color|-image)?|' + re.escape(re.sub(r'-(\w)', lambda m: m[1].upper(), prop)) + r')\s*:', row): continue
                score = 1 + (2 if name == hint else 0)
                before = ' '.join(lines[max(0, i - 25):i + 1])
                head = before.rsplit('{', 1)[0].rsplit('}', 1)[-1] if '{' in before else ''
                score += 4 * all(w in head for w in last) + any(w in before for w in last) if last else 0
                if score > top: best, top = (name, i + 1), score
            if best and best[0] == hint and top >= 6: break
        return best if top >= 3 or best and top >= 2 and hint else None

    def mapped(self, url_or_data, line, column, fetch):
        """Through a source map: the file and the line that a person wrote."""
        if url_or_data not in self.maps:
            try:
                raw = base64.b64decode(url_or_data.split(',', 1)[1]) if url_or_data.startswith('data:') and 'base64' in url_or_data[:80] else fetch(url_or_data)
                data = json.loads(raw)
                self.maps[url_or_data] = (data['sources'], decode(data['mappings']))
            except (ValueError, KeyError, OSError, IndexError, TypeError): self.maps[url_or_data] = None
        got = self.maps[url_or_data]
        if not got or line >= len(got[1]): return None, None
        row = [s for s in got[1][line] if s[0] <= column] or got[1][line][:1]
        if not row: return None, None
        return self.named(got[0][row[-1][1]]), row[-1][2] + 1

    # ------------------------------------------------------------ where an element is written

    def element(self, about):
        """The file and line of the element, as near as it can be told. about = what page.js knows."""
        hint = self.named(about.get('file')) if about.get('file') else None
        if hint and about.get('line'): return hint, about['line']
        cls, text = about.get('cls', ''), about.get('text', '')
        names = [c for c in cls.split() if len(c) > 1]
        best, top = None, 0
        for file in ([hint] if hint else [n for n in self.text if n.endswith(VIEWS) and not re.search(r'\.(test|spec|stories|config)\.', n)]):
            for i, row in enumerate(self.lines[file]):
                score = 0
                if names:
                    if cls in row: score += 6
                    else:
                        have = sum(1 for c in names if re.search(r'(?<![\w-])' + re.escape(c) + r'(?![\w-])', row))
                        if have: score += 5 * have / len(names) if have == len(names) or len(names) > 3 and have / len(names) > .7 else 0
                if about.get('id') and re.search(r'id=["\'{`]+' + re.escape(about['id']), row): score += 6
                if len(text) > 2 and text[:40] in row: score += 4
                if len(about.get('aria', '')) > 2 and about['aria'] in row: score += 4
                if score and re.search('<' + re.escape(about.get('tag', '')) + r'\b', row): score += 1
                if score > top: best, top = (file, i + 1), score
        return best if top >= 4 else ((hint, None) if hint else None)

    def holds(self, file, line, word):
        """The line near here where this class is written."""
        rows = self.lines.get(file, [])
        for d in range(0, 12):
            for i in {(line or 1) - 1 + d, (line or 1) - 1 - d}:
                if 0 <= i < len(rows) and re.search(r'(?<![\w:/-])' + re.escape(word) + r'(?![\w/-])', rows[i]): return i + 1
        return line

    def dark_drawing(self, address):
        """Is this SVG file drawn in dark colours, or in none, which means black?"""
        import colour as c
        name = urllib.parse.unquote(urllib.parse.urlparse(address).path).rsplit('/', 1)[-1]
        for folder, inside, files in os.walk(self.root):
            inside[:] = [d for d in inside if d not in AWAY and not d.startswith('.')]
            if name not in files: continue
            text = (Path(folder) / name).read_text(encoding='utf-8', errors='replace')
            if 'prefers-color-scheme' in text: return False
            used = [c.parse(v) for v in re.findall(r'(?:fill|stroke|stop-color)\s*[=:]\s*["\']?\s*(#[0-9a-fA-F]{3,8}|black|white|rgba?\([^)]*\))', text)]
            return any(v and c.lum(v) < .1 for v in used) or not re.search(r'fill\s*[=:]', text)
        return False

    def attribute(self, file, prop, value):
        """The line where a colour is written as an attribute: stroke="#111827"."""
        import colour as c
        rgb, name = c.parse(value), re.sub(r'-(\w)', lambda m: m[1].upper(), prop)
        for i, row in enumerate(self.lines.get(file, [])):
            for m in re.finditer(r'\b(?:' + re.escape(prop) + '|' + name + r')\s*[=:]\s*\{?\s*["\'`]([^"\'`]+)', row):
                if m[1].strip().lower() == value.lower() or rgb and c.parse(m[1]) == rgb: return i + 1
        return None

    # ------------------------------------------------------------ how this project does it

    def facts(self):
        d, css = self.deps, '\n'.join(t for n, t in self.text.items() if n.endswith(STYLES) or n.endswith(('.vue', '.svelte', '.html', '.htm', '.astro')))
        both = css + '\n'.join(t for n, t in self.text.items() if n.endswith(('.jsx', '.tsx', '.js', '.ts')))
        out = dict(tailwind=0, dark='', vars=len(re.findall(r'var\(--', both)), libs=[], cssinjs='', next='next' in d)
        if 'tailwindcss' in d or '@tailwindcss/vite' in d or '@tailwindcss/browser' in both or 'cdn.tailwindcss.com' in both or re.search(r'@import\s+["\']tailwindcss|@tailwind\s+base', css):
            out['tailwind'] = 4 if re.search(r'@import\s+["\']tailwindcss|@tailwindcss/(vite|postcss|browser)', both + json.dumps(d)) or re.match(r'[^\d]*4(\.|$)', str(d.get('tailwindcss', ''))) else 3
            config = ''.join(t for n, t in self.text.items() if 'tailwind.config' in n)
            m = re.search(r'darkMode\s*:\s*\[?\s*["\'](\w+)["\'](?:\s*,\s*(["\'`])((?:(?!\2).)+))?', config + both)
            v = re.search(r'@custom-variant\s+dark\s*\(([^;]*)\)\s*;', css)
            out['dark'] = (v[1] if v else 'media') if out['tailwind'] == 4 else ((m[3] or '.dark') if m and m[1] != 'media' else 'media')
            out['uses'] = len(re.findall(r'(?<![\w-])dark:[\w-]', both))
            greys = re.findall(r'(?:bg|text|border)-(gray|slate|zinc|neutral|stone)-\d', both)
            out['grey'] = max(set(greys), key=greys.count) if greys else 'gray'
        for name, dep in (('MUI', '@mui/material'), ('Chakra UI', '@chakra-ui/react'), ('Ant Design', 'antd'), ('Mantine', '@mantine/core'), ('Element Plus', 'element-plus'), ('Vuetify', 'vuetify'), ('Naive UI', 'naive-ui'), ('Bootstrap', 'bootstrap'), ('daisyUI', 'daisyui'), ('Radix Themes', '@radix-ui/themes'), ('next-themes', 'next-themes')):
            if dep in d: out['libs'].append(name)
        if 'Bootstrap' not in out['libs'] and re.search(r'bootstrap(@5|[./]5|\.min\.css)', both): out['libs'].append('Bootstrap')
        if (self.root / 'components.json').exists(): out['libs'].append('shadcn/ui')
        for name in ('styled-components', '@emotion/styled', '@emotion/react', 'styled-jsx', '@vanilla-extract/css', '@stitches/react'):
            if name in d: out['cssinjs'] = name; break
        return out

    # ------------------------------------------------------------ without a browser: what looks wrong in the code

    def guess(self):
        """Colours that are written straight into the code and have no twin for the dark. Read line by line, so only a guess."""
        out, facts = [], self.facts()
        dark = re.compile(r'prefers-color-scheme:\s*dark|\.dark\b|\[data-[\w-]+[~|^$*]?=["\']?dark|\.theme-dark|\.dark-(mode|theme)')
        for name, rows in self.lines.items():
            depth, inside = 0, None
            for i, row in enumerate(rows):
                if name.endswith(STYLES + ('.vue', '.svelte', '.html', '.htm', '.astro')):
                    if inside is None and dark.search(row) and '{' in ''.join(rows[i:i + 2]): inside = depth
                    m = re.search(r'(?<![\w-])(color|background(?:-color)?|border(?:-\w+)*|fill|stroke|box-shadow)\s*:\s*([^;}{]*(?:#[0-9a-fA-F]{3,8}\b|\brgba?\(|\bwhite\b|\bblack\b)[^;}{]*)', row)
                    if m and inside is None and 'var(--' not in m[2] and 'light-dark(' not in m[2] and not re.match(r'\s*--', row): out.append((name, i + 1, f'{m[1]}: {m[2].strip()}'[:70]))
                    depth += row.count('{') - row.count('}')
                    if inside is not None and depth <= inside and '}' in row: inside = None
                if facts['tailwind'] and name.endswith(VIEWS):
                    for m in re.finditer(r'(["\'`])((?:(?!\1).)*?(?<![\w-])(?:bg|text|border)-(?:white|black|gray|slate|zinc|neutral|stone)[\w/-]*(?:(?!\1).)*)\1', row):
                        have = {re.sub(r'^.*dark:(?:[\w-]+:)*(\w+)-.*$', r'\1', c) for c in m[2].split() if 'dark:' in c}
                        bad = [c for c in m[2].split() if re.fullmatch(r'(bg|text|border)-(white|black|(gray|slate|zinc|neutral|stone)-\d+)', c) and c.split('-')[0] not in have]
                        if bad: out.append((name, i + 1, ' '.join(bad[:4])))
                elif name.endswith(('.jsx', '.tsx', '.js', '.ts', '.vue', '.svelte')):
                    m = re.search(r'\b(color|background|backgroundColor|borderColor|border|fill|stroke|boxShadow)\s*[:=]\s*\{?\s*["\'`]([^"\'`]*(?:#[0-9a-fA-F]{3,8}\b|rgba?\()[^"\'`]*)', row)
                    if m: out.append((name, i + 1, f'{m[1]}: {m[2]}'[:70]))
        return out


def decode(text):
    """The letters of a source map as rows of (column, file, line)."""
    table = {c: i for i, c in enumerate('ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+/')}
    rows, file, line = [], 0, 0
    for row in text.split(';'):
        out, column = [], 0
        for part in row.split(',') if row else []:
            values, shift, value = [], 0, 0
            for c in part:
                n = table[c]
                value += (n & 31) << shift
                if n & 32: shift += 5
                else: values.append(-(value >> 1) if value & 1 else value >> 1); shift = value = 0
            column += values[0]
            if len(values) >= 4: file += values[1]; line += values[2]; out.append((column, file, line))
        rows.append(out)
    return rows
