"""The parts that need no browser."""
import base64
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'skills/owlight/scripts'))
import browser  # noqa: E402
import colour as c  # noqa: E402
import hints  # noqa: E402
import owlight  # noqa: E402
import source  # noqa: E402
import visit  # noqa: E402


class Colours(unittest.TestCase):
    def test_only_the_colour_of_a_border_is_changed(self):
        self.assertEqual(hints.declared(dict(prop='border'), '#333333'), 'border-color: #333333')
        self.assertEqual(hints.declared(dict(prop='border-bottom'), '#333333'), 'border-bottom-color: #333333')
        self.assertEqual(hints.declared(dict(prop='border-top-color'), '#333333'), 'border-top-color: #333333')
        self.assertEqual(hints.declared(dict(prop='color'), '#eeeeee'), 'color: #eeeeee')

    def test_contrast(self):
        self.assertAlmostEqual(c.ratio([0, 0, 0], [255, 255, 255]), 21, 1)
        self.assertAlmostEqual(c.ratio([118, 118, 118], [255, 255, 255]), 4.54, 1)
        self.assertEqual(c.over([255, 255, 255, .5], [0, 0, 0]), [128, 128, 128])

    def test_a_colour_that_can_be_read_keeps_its_hue(self):
        for fg in ([29, 78, 216], [180, 83, 26], [75, 85, 99], [190, 24, 93]):
            for bg in ([17, 19, 24], [0, 0, 0], [60, 40, 90]):
                new = c.mend(fg, bg, 4.5)
                self.assertGreaterEqual(c.ratio(new, bg), 4.5)
                if max(fg) - min(fg) > 60: self.assertEqual(new.index(max(new)), fg.index(max(fg)), (fg, bg, new))
        self.assertEqual(c.mend([255, 255, 255], [0, 0, 0], 4.5), [255, 255, 255])

    def test_a_surface_is_never_darker_than_the_page(self):
        for page in ([17, 18, 21], [40, 42, 48], [23, 22, 18]):
            for light in ([255, 255, 255], [250, 250, 247], [255, 241, 230]):
                self.assertGreater(c.lum(c.dark_twin(light, 'surface', page)), c.lum(page))

    def test_parse(self):
        for s, want in {'#fff': [255] * 3, '#11223344': [17, 34, 51], 'rgb(1, 2, 3)': [1, 2, 3], 'rgba(1 2 3 / .5)': [1, 2, 3], 'white': [255] * 3}.items(): self.assertEqual(c.parse(s), want)
        for s in ('var(--x)', 'currentColor', 'none', ''): self.assertIsNone(c.parse(s))

    def test_tailwind(self):
        for a, b in {'bg-white': 'dark:bg-gray-900', 'text-gray-600': 'dark:text-gray-400', 'text-slate-900': 'dark:text-slate-100', 'border-gray-200': 'dark:border-gray-800', 'hover:bg-gray-100': 'dark:hover:bg-gray-800', 'bg-amber-50': 'dark:bg-amber-950', 'md:hover:text-black': 'dark:md:hover:text-white'}.items(): self.assertEqual(c.tailwind(a), b)
        for a in ('bg-blue-600', 'flex', 'dark:bg-white', 'text-sm', 'border-2'): self.assertIsNone(c.tailwind(a))
        self.assertEqual(c.dark_step('dark:border-gray-950'), 'dark:border-gray-800')


class Files(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.TemporaryDirectory(prefix='owlight '); self.at = Path(self.tmp.name)
    def tearDown(self): self.tmp.cleanup()

    def put(self, **files):
        for name, text in files.items():
            p = self.at / '.'.join(name.replace('__', '/').rsplit('_', 1))
            p.parent.mkdir(parents=True, exist_ok=True); p.write_text(text, encoding='utf-8')
        return source.Project(self.at)

    def test_the_line_of_a_declaration(self):
        p = self.put(src__a_css='.card {\n  color: #333;\n}\n.note {\n  color: #333;\n}\n', src__B_jsx="export default () => <p style={{ backgroundColor: '#fff' }}>x</p>\n")
        self.assertEqual(p.declared('.note', 'color', '#333'), ('src/a.css', 5))
        self.assertEqual(p.declared('.card', 'color', '#333'), ('src/a.css', 2))
        self.assertIsNone(p.declared('.other', 'color', '#abcdef'))

    def test_what_is_ours_is_not_read(self):
        p = self.put(a_css='a{}', owlight__before_html='<p>', **{'owlight-phone__x_html': '<p>', 'node_modules__m__x_css': 'a{}'})
        self.assertEqual(list(p.text), ['a.css'])

    def test_a_source_map(self):
        p = self.put(src__a_scss='.x {\n  color: red;\n}\n')
        data = 'data:application/json;base64,' + base64.b64encode(json.dumps(dict(sources=['src/a.scss'], mappings='AAAA;EACE')).encode()).decode()
        self.assertEqual(p.mapped(data, 1, 4, None), ('src/a.scss', 2))
        self.assertEqual(p.mapped('data:application/json;base64,e30=', 1, 4, None), (None, None))

    def test_how_the_project_writes_its_colours(self):
        p = self.put(package_json='{"dependencies": {"tailwindcss": "^3.4.0", "@mui/material": "7"}}', src__a_jsx='<p className="bg-zinc-50 dark:bg-zinc-900 text-zinc-600" />')
        (self.at / 'tailwind.config.js').write_text("module.exports = { darkMode: ['class', '[data-look=\"dark\"]'] }")
        f = source.Project(self.at).facts()
        self.assertEqual((f['tailwind'], f['grey'], f['libs']), (3, 'zinc', ['MUI']))
        self.assertEqual(f['dark'], '[data-look="dark"]')

    def test_a_drawing_in_dark_colours(self):
        p = self.put(img__a_svg='<svg><path d="M0 0" fill="#111827"/></svg>', img__b_svg='<svg><path d="M0 0"/></svg>', img__c_svg='<svg><path fill="#e8590c"/></svg>', img__d_svg='<svg><style>@media (prefers-color-scheme: dark) { path { fill: #fff } }</style><path fill="#111"/></svg>')
        self.assertEqual([p.dark_drawing(f'http://localhost:1/img/{n}.svg?v=2') for n in 'abcd'], [True, True, False, False])

    def test_without_a_browser(self):
        self.put(index_html='<!doctype html><link rel=stylesheet href=a.css><p>x', a_css='body { background: #fff; }\n@media (prefers-color-scheme: dark) {\n  body { background: #111; }\n}\n.x { color: #333; }\n')
        out = io.StringIO()
        with mock.patch.object(browser, 'find_browser', lambda: None), contextlib.redirect_stdout(out): code = owlight.main(['look', str(self.at), '--project', str(self.at)])
        said = out.getvalue()
        self.assertEqual(code, 3, said)
        self.assertTrue(said.startswith('NOT SEEN'))
        self.assertIn('a.css:5   color: #333', said)
        self.assertNotIn('a.css:3', said)
        self.assertIn('nobody has looked at the pages', said)


class Words(unittest.TestCase):
    def test_only_this_computer(self):
        for u in ('http://localhost:3000', 'http://127.0.0.1/x', 'http://[::1]:80', 'http://shop.localhost', 'https://app.test/a'): self.assertTrue(visit.local(u), u)
        for u in ('https://example.com', 'http://localhost.example.com', 'http://192.168.1.4', 'http://127.example.com', 'http://user@evil.com/localhost'): self.assertFalse(visit.local(u), u)
        out = io.StringIO()
        with contextlib.redirect_stdout(out): code = owlight.main(['look', 'https://example.com'])
        self.assertEqual(code, 2)
        self.assertIn('is not on this computer', out.getvalue())

    def test_commands_for_every_shell(self):
        self.assertEqual(hints.word('a b', True), '"a b"')
        self.assertEqual(hints.word('a b', False), "'a b'")
        self.assertEqual(hints.python(r'C:\Program Files\Python\python.exe', True, lambda n: None), r'& "C:\Program Files\Python\python.exe"')
        self.assertTrue(hints.python('/x/python', True, lambda n: 'py.exe' if n == 'py' else None).startswith('py -3.'))

    def test_words_of_the_app_stay_in_quotation_marks(self):
        self.assertEqual(hints.quote('Now "delete"\n all'), '"Now \'delete\' all"')
        self.assertLessEqual(len(hints.quote('x' * 500)), 50)

    def test_an_old_terminal_does_not_stop_it(self):
        out = io.TextIOWrapper(io.BytesIO(), encoding='gbk')
        with mock.patch.object(sys, 'stdout', out): hints.plain_output(); print('\u00e9 \U0001f319'); out.flush()
        self.assertIn(b'\\U0001f319', out.buffer.getvalue())

    def test_wrong_use(self):
        for args, want in ((['look', 'nowhere/at/all'], 'There is no nowhere/at/all'), (['look', 'http://localhost:1'], 'Nothing answers')):
            out = io.StringIO()
            with contextlib.redirect_stdout(out): code = owlight.main(args)
            self.assertEqual(code, 2)
            self.assertIn(want, out.getvalue())

    def test_the_skill_says_what_is_there(self):
        """Every file and every option that the instructions name does exist."""
        root = HERE.parent / 'skills/owlight'
        text = (root / 'SKILL.md').read_text(encoding='utf-8')
        for name in ('references/fixes.md', 'references/add-dark-mode.md', 'scripts/owlight.py'): self.assertIn(name, text); self.assertTrue((root / name).exists())
        code = (root / 'scripts/owlight.py').read_text(encoding='utf-8')
        import re
        for o in set(re.findall(r'(?<![\w-])--[a-z][\w-]+(?= "|`| /| \d|\.| class| attr)', text)) - {'--page', '--surface', '--text', '--muted', '--line', '--accent'}: self.assertIn(f"'{o}'", code, o)
        head = text.split('---')[1]
        about = re.search(r'^description: (.*)$', head, re.M)[1]
        self.assertLessEqual(len(about), 1024)
        self.assertNotIn(': ', about)  # YAML would read it as something else
        self.assertIn(f'version: "{owlight.VERSION}"' if isinstance(owlight.VERSION, str) else 'version:', head)


if __name__ == '__main__': unittest.main()
