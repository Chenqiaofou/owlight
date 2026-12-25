"""Every kind of fault, once ill and once well, in a real browser: it has to be found, and nothing else may be said.

    python3 tests/all.py                        # all of them, several at once: about a minute
    python3 -m unittest discover tests          # the same, one after the other
"""
import json
import os
import re
import shutil
import sys
import tempfile
import threading
import time
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'skills/owlight/scripts'))
import browser  # noqa: E402
import hints  # noqa: E402
import owlight  # noqa: E402
import source  # noqa: E402
import visit  # noqa: E402

# page -> the only kinds of problem that may be reported for the ill one
ILL = {'text': {'text'}, 'gradient': {'text'}, 'on-picture': {'text'}, 'icon': {'icon'}, 'border': {'edge'}, 'logo': {'picture'}, 'popup': {'block'}, 'tooltip': {'block'}, 'controls': {'controls'}, 'field': {'block'},
       'chart-svg': {'chart'}, 'chart-canvas': {'chart'}, 'code': {'block'}, 'selection': {'selection'}, 'focus': {'focus'}, 'chosen': {'chosen'}, 'block': {'block'}, 'shadow': {'edge'}, 'hover': {'hover'}, 'glare': {'hover'}, 'line': {'bright-line'}}


@unittest.skipUnless(browser.find_browser(), 'no browser here')
class Pages(unittest.TestCase):
    """All pages that follow the computer, in one visit."""

    @classmethod
    def setUpClass(cls):
        project = source.Project(HERE / 'pages')
        project.facts_now = project.facts()
        url = owlight.serve(HERE / 'pages')
        names = [f'/{n}-{s}.html' for n in ILL for s in ('sick', 'well')] + ['/traps.html']
        with browser.Browser() as b:
            v = visit.Look(b, project)
            cls.how = v.begin(url + 'text-well.html')
            results, cls.failed, cls.rest = v.tour(url + 'text-well.html', 60, names, 4)
            cls.facts = v.facts
        cls.project, cls.all = project, {}
        for r in results: cls.all[r['label']] = hints.gather([r], project), r

    def sure(self, page): return [p for p in self.all[page][0] if p['sure']]

    def test_every_page_was_opened(self):
        self.assertEqual(self.how['kind'], 'system')
        self.assertEqual((self.failed, self.rest), ({}, []))
        self.assertEqual(len(self.all), 2 * len(ILL) + 1)

    def test_ill(self):
        for n, kinds in ILL.items():
            with self.subTest(n):
                got = self.sure(f'/{n}-sick.html')
                if n == 'controls':  # nothing on the page itself gives it away except the fields
                    self.assertTrue({p['kind'] for p in got} <= {'controls'})
                    self.assertGreater(sum(self.all[f'/{n}-sick.html'][1]['dark']['facts']['canvas']), 700)
                else: self.assertEqual({p['kind'] for p in got}, kinds, [(p['kind'], [f['name'] for f in p['found']]) for p in got])

    def test_well(self):
        for n in ILL:
            with self.subTest(n): self.assertEqual([(p['kind'], p['found'][0]['name'], p['found'][0].get('c')) for p in self.sure(f'/{n}-well.html')], [])

    def test_bright_lines(self):
        """Borders, rules, a line between columns, a border made of a shadow. One colour in five rules is one problem."""
        got = [p for p in self.all['/line-sick.html'][0] if p['kind'] == 'bright-line']
        self.assertEqual(sorted((len(p['found']), p['sure']) for p in got), [(1, True), (5, True)])
        many, named = sorted(got, key=lambda p: -len(p['found']))
        self.assertIn('the same colour is written in 5 rules. Give it a name, such as `--line: #e5e5ea`', hints.fix(many, self.project, self.facts, self.how))
        self.assertIn('`--rule` needs another value in the dark, something like #3', hints.fix(named, self.project, self.facts, self.how))
        maybe = [p for p in self.all['/line-well.html'][0] if p['kind'] == 'bright-line']
        self.assertEqual([(p['found'][0]['says'], p['sure']) for p in maybe], [('A pale red, nobody knows why', False)])  # not sure is allowed there, and nothing else

    def test_traps(self):
        self.assertEqual([(p['kind'], [(f['name'], f['says'], f.get('c')) for f in p['found']]) for p in self.sure('/traps.html')], [])

    def test_the_line_is_named(self):
        """The file and the line of the declaration, not only the element."""
        for n, want in {'text': 'color: #4b5563', 'block': 'background: #ffffff', 'shadow': 'box-shadow', 'hover': 'background: #f3f4f6', 'focus': 'outline: 2px solid #111827', 'border': 'border-color: #12141a', 'code': 'background: #f6f8fa', 'popup': 'background: #ffffff', 'chosen': 'background: #111318', 'line': '#e5e5ea'}.items():
            with self.subTest(n):
                rows = [w for p in self.sure(f'/{n}-sick.html') for w in hints.places(p, self.project)]
                said = [(HERE / 'pages' / w.rsplit(':', 1)[0]).read_text(encoding='utf-8').split('\n')[int(w.rsplit(':', 1)[1]) - 1] for w in rows]
                self.assertTrue(any(want in s for s in said), (rows, said))

    def test_a_variable_that_fits_is_suggested(self):
        p = self.sure('/block-sick.html')[0]
        self.assertIn('#', hints.fix(p, self.project, self.facts, self.how))


class Server:
    """A small server that notes what was asked of it, and can be slow with pictures."""

    def __init__(self, folder, slow=0):
        asked, got = self.asked, self.got = [], []  # what would have changed something, and what was only opened

        class Handler(SimpleHTTPRequestHandler):
            def __init__(self, *a): super().__init__(*a, directory=str(folder))
            def log_message(self, *a): pass

            def do_GET(self):
                got.append(self.path)
                if self.path.endswith('.svg'): time.sleep(slow)
                try: super().do_GET()
                except OSError: pass

            def do_POST(self): asked.append(self.path); self.send_response(204); self.end_headers()
        self.http = ThreadingHTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self.http.server_port}/'
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    def __enter__(self): return self
    def __exit__(self, *a): self.http.shutdown(); self.http.server_close()


def run(folder, *more, target='.', do='look'):
    """The command, in this process. Returns (exit code, what it printed)."""
    import io
    from contextlib import redirect_stdout
    out, was = io.StringIO(), os.getcwd()
    try:
        os.chdir(folder)
        with redirect_stdout(out): code = owlight.main([do, *([target] if target else []), *more])
    finally: os.chdir(was)
    return code, out.getvalue()


@unittest.skipUnless(browser.find_browser(), 'no browser here')
class Pictures(unittest.TestCase):
    """Windows and Linux draw only the front tab of a window. A picture of another one never arrived, and the visit hung."""

    def setUp(self): self.tmp, self.ask = Path(tempfile.mkdtemp(prefix='owlight test ')), browser.Tab.ask
    def tearDown(self): browser.Tab.ask = self.ask; shutil.rmtree(self.tmp, ignore_errors=True)

    def no_picture(self, when):
        """A browser that does not draw: when(address, how many pictures were asked for there) says which."""
        real, asked = self.ask, {}

        def ask(tab, method, wait=30, **more):
            if method == 'Page.captureScreenshot':
                at = real(tab, 'Runtime.evaluate', expression='location.pathname', returnByValue=True)['result']['value']
                asked[at] = asked.get(at, 0) + 1
                if when(at, asked[at]): raise browser.NoAnswer('no answer')
            return real(tab, method, wait, **more)
        browser.Tab.ask = ask
        return asked

    def test_a_window_for_every_tab(self):
        colours, seen, went = ['#ff0000', '#00ff00', '#0000ff', '#ffff00', '#00ffff', '#ff00ff'], {}, []
        with browser.Browser() as b:
            c, more = b.context(), b.context()
            tabs = [browser.Tab(b, c) for _ in colours]
            windows = {b.ask('Browser.getWindowForTarget', targetId=t.target)['windowId'] for t in tabs}
            self.assertEqual(len(windows), len(tabs), 'two tabs in one window: only one of them is drawn')
            eye = browser.Tab(b)

            def work(n, t):
                try:
                    t.js(f'document.body.style.background="{colours[n]}"')
                    for _ in range(5): seen[n] = t.shot(clip=(10, 10, 4, 4))
                except browser.Gone as e: went.append(str(e))
            threads = [threading.Thread(target=work, args=x) for x in enumerate(tabs)]
            for t in threads: t.start()
            late = [browser.Tab(b, more) for _ in range(2)]  # a tab that is opened meanwhile takes the front
            for t in threads: t.join()
            self.assertEqual((went, b.careful, len(late)), ([], False, 2))
            for n, data in seen.items():
                got = eye.js('(async()=>{const i=new Image();i.src="data:image/png;base64,%s";await i.decode();const c=new OffscreenCanvas(1,1).getContext("2d");c.drawImage(i,0,0);return[...c.getImageData(0,0,1,1).data].slice(0,3)})()' % data)
                self.assertEqual('#%02x%02x%02x' % tuple(got), colours[n])

    def app(self):
        for f in (HERE / 'pages/apps/lines').iterdir(): shutil.copy(f, self.tmp)
        return self.tmp

    def test_one_picture_that_does_not_come(self):
        self.no_picture(lambda at, n: at == '/account.html' and n in (2, 3))  # both tries, so new tabs are needed
        code, said = run(self.app())
        self.assertEqual(code, 1, said)
        self.assertIn('Opened 2 pages', said)
        self.assertNotIn('NOT SEEN', said)
        self.assertIn('Also opened what is behind "More"', said)

    def test_a_page_without_pictures(self):
        """The other pages are still judged, and nobody is told that all is well."""
        self.no_picture(lambda at, n: at == '/account.html')
        code, said = run(self.app())
        self.assertEqual(code, 1, said)
        self.assertIn('NOT SEEN: /account.html.', said)
        self.assertIn('Text that is hard to read', said)
        self.assertNotIn('Not opened', said)
        browser.Tab.ask = self.ask
        code, said = run(self.tmp)  # it was named, so the next visit looks there
        self.assertIn('Opened 2 pages', said)
        self.assertNotIn('NOT SEEN', said)
        self.assertRegex(said, r'0 fixed, \d+ left, 0 new')

    def test_a_part_without_pictures(self):
        """What could not be seen the second time is not called mended."""
        at = self.tmp
        for f in (HERE / 'pages/apps/lines').iterdir(): shutil.copy(f, at)
        code, said = run(at)
        self.assertRegex(said, r'A block that stays light: <div#menu>')
        real = visit.Look.measure

        def measure(look, tab, eye, roots=None):
            if roots and tab.js('getComputedStyle(document.querySelector("#menu")||document.body).display!=="none"') and tab.js('location.pathname') != '/account.html': raise browser.NoPicture('the browser gives no picture of it')
            return real(look, tab, eye, roots)
        visit.Look.measure = measure
        try: code, said = run(at)
        finally: visit.Look.measure = real
        self.assertEqual(code, 1, said)
        self.assertIn('NOT SEEN: / (menus and windows).', said)
        self.assertIn('could not be checked, because it was not seen this time', said)
        self.assertRegex(said, r'0 fixed, \d+ left, 0 new')

    def test_no_pictures_at_all(self):
        self.no_picture(lambda at, n: True)
        code, said = run(self.app())
        self.assertEqual(code, 3, said)
        self.assertIn('NOT SEEN: the page opens, but the browser gives no picture of it', said)


@unittest.skipUnless(browser.find_browser(), 'no browser here')
class Apps(unittest.TestCase):
    """Whole visits: the first, and the one after the changes."""

    def setUp(self): self.tmp = Path(tempfile.mkdtemp(prefix='owlight test '))  # with a space, as on many computers
    def tearDown(self): shutil.rmtree(self.tmp, ignore_errors=True)

    def app(self, name, into='app'):
        to = self.tmp / into
        to.mkdir(exist_ok=True)
        for f in (HERE / 'pages/apps' / name).iterdir(): shutil.copy(f, to)
        return to

    def test_white_flash_then_mended(self):
        at = self.app('flash-sick')
        code, said = run(at)
        self.assertEqual(code, 1, said)
        self.assertIn('A white flash before the page turns dark', said)
        self.assertIn('localStorage.getItem("theme")==="dark"', said)
        self.assertIn('1 thing to fix', said)
        self.app('flash-well')
        code, said = run(at)
        self.assertEqual(code, 0, said)
        self.assertIn('1 fixed, 0 left, 0 new', said)
        self.assertIn('The light theme looks the same as before', said)
        self.assertTrue((at / 'owlight/before-after.html').exists())

    def test_window_outside_of_the_theme(self):
        at = self.app('outside-sick')
        code, said = run(at)
        self.assertEqual(code, 1, said)
        self.assertIn('A pop-up that stays light', said)
        self.assertIn('after pressing "Open details"', said)
        self.assertIn('Set the theme on <html> instead', said)
        self.app('outside-well')
        code, said = run(at)
        self.assertEqual(code, 0, said)
        self.assertIn('fixed, 0 left, 0 new', said)

    def test_a_border_nobody_thought_of(self):
        """All surfaces and texts are mended, only `--line` has no dark value. That was "0 left" once."""
        at = self.app('lines')
        code, said = run(at)
        self.assertEqual(code, 1, said)
        self.assertIn('`--line` is #e5e5ea in the dark too', said)
        css = at / 'style.css'
        dark = 'html.dark{color-scheme:dark;--bg:#101114;--ink:#f2f2f7}\nhtml.dark .card,html.dark #menu{background:#1c1d21} html.dark a{color:#6ea8ff} html.dark .hint,html.dark .quiet{color:#a5a5ad} html.dark td{border-color:#33343a}\n'
        css.write_text(css.read_text(encoding='utf-8') + dark, encoding='utf-8')
        code, said = run(at)
        self.assertEqual((code, said.count('\n 2. A')), (1, 0), said)
        self.assertRegex(said, r'\n 1\. A line that glares')
        self.assertIn('1 left, 0 new', said)
        css.write_text(css.read_text(encoding='utf-8') + 'html.dark{--line:#37373b}\n', encoding='utf-8')
        code, said = run(at)
        self.assertEqual(code, 0, said)
        self.assertIn('0 left, 0 new', said)

    def test_a_block_with_a_border_of_its_own(self):
        """The border can only be seen when the block is dark. It is named before that."""
        at = self.app('lines')
        css = at / 'style.css'
        css.write_text(css.read_text(encoding='utf-8').replace('.card{background:#fff;border:1px solid var(--line)', '.card{background:#fff;border:1px solid #dcdce2'), encoding='utf-8')
        code, said = run(at)
        self.assertIn('Its border stays #dcdce2 and will glare then', said)

    def test_choice_is_forgotten(self):
        code, said = run(self.app('forgets-sick'))
        self.assertEqual(code, 1)
        self.assertIn('The choice is forgotten', said)

    def test_no_dark_mode_yet(self):
        at = self.app('none')
        code, said = run(at)
        self.assertEqual(code, 1)
        self.assertIn('There is no dark mode yet', said)
        rows = dict(re.findall(r'^  (--\S+)\s+#\w+\s+(#\w+)', said, re.M))
        self.assertTrue({'--page', '--surface', '--text', '--line'} <= set(rows), said)
        self.assertIn('app.css', said)

    def test_the_light_theme_is_watched(self):
        at = self.app('flash-sick')
        run(at)
        css = at / 'app.css'
        css.write_text(css.read_text().replace('color: #1f2937', 'color: #c4c8ce'))
        code, said = run(at)
        self.assertIn('The LIGHT theme looks different', said)
        self.assertIn('hard to read now', said)

    def test_everything_that_was_ill_is_judged_mended(self):
        """All ill pages, then the well ones under the same names."""
        at = self.tmp / 'all'
        at.mkdir()
        links = ''.join(f'<p><a href="{n}.html">{n}</a></p>' for n in ILL)
        for f in ('base.css', 'logo.svg', 'logo-dark.svg'): shutil.copy(HERE / 'pages' / f, at)
        (at / 'index.html').write_text(f'<!doctype html><title>all</title><link rel="stylesheet" href="base.css">{links}')
        for n in ILL: shutil.copy(HERE / f'pages/{n}-sick.html', at / f'{n}.html')
        code, said = run(at, '--most', '40', '--json')
        self.assertEqual(code, 1)
        first = json.loads(said)
        self.assertEqual(len(first['pages']), len(ILL) + 1)
        for n in ILL: shutil.copy(HERE / f'pages/{n}-well.html', at / f'{n}.html')
        code, said = run(at, '--most', '40', '--json')
        second = json.loads(said)
        self.assertEqual(second['problems'], [])
        self.assertEqual(len(second['fixed']), len(first['problems']))
        self.assertEqual(code, 0)

    def test_views_behind_buttons_and_a_hidden_switch(self):
        at = self.app('views-sick')
        code, said = run(at)
        self.assertEqual(code, 1, said)
        self.assertIn('Opened 3 pages', said)
        self.assertIn('/ > Notes', said)
        self.assertIn('The dark comes from the button "Darkmode"', said)
        self.assertIn('2 things to fix', said)  # the note and the soft words, but not the photo of the night
        self.assertNotIn('picture', said.split('Suggested next step')[0])
        self.app('views-well')  # it also has one more button before the others
        code, said = run(at)
        self.assertEqual(code, 0, said)
        self.assertIn('Opened 3 pages', said)
        self.assertIn('2 fixed, 0 left, 0 new', said)

    def test_the_button_is_pressed_even_if_the_app_follows_the_computer(self):
        code, said = run(self.app('both-sick'))
        self.assertEqual(code, 1, said)
        self.assertIn('The choice is forgotten', said)
        code, said = run(self.app('both-well', 'well'))
        self.assertEqual(code, 0, said)
        self.assertIn('It works, and the choice is still there', said)

    def test_one_colour_in_many_rules_is_one_problem(self):
        code, said = run(self.app('many'))
        self.assertEqual(code, 1, said)
        self.assertIn('2 things to fix', said)
        self.assertIn('the same colour is written in 3 rules', said)
        self.assertIn('`:root { color-scheme: light dark }`', said)  # nothing on the page shows it, except the white canvas

    def test_nothing_dangerous_is_pressed_and_nothing_is_sent(self):
        with Server(HERE / 'pages/apps/danger') as s:
            code, said = run(self.tmp, target=s.url)
            self.assertEqual((code, s.asked), (0, []), said)
            self.assertIn('2 requests that could have changed data were stopped', said)  # the menu, once in the light and once in the dark, and nothing else
            self.assertIn('Also opened what is behind "More".', said)

    def test_nobody_is_signed_out(self):
        """A link is opened, not pressed, so nothing stops it. `/session/end` was opened once, although it said "Sign out"."""
        with Server(HERE / 'pages/apps/leaving') as s:
            code, said = run(self.tmp, target=s.url)
            self.assertEqual((s.asked, sorted(set(s.got) - {'/favicon.ico'})), ([], ['/', '/offers.html']), said)
            self.assertIn('Opened 2 pages', said)

    def test_nothing_is_made_or_started(self):
        """"New chat" and "Sync" were pressed like the buttons to other pages, and a link that is only a bin was opened. They are left alone, but their colours are measured all the same."""
        with Server(HERE / 'pages/apps/making') as s:
            code, said = run(self.tmp, target=s.url)
            self.assertEqual((s.asked, sorted(set(s.got) - {'/favicon.ico'})), ([], ['/', '/trash/']), said)
            self.assertIn(': /, /trash/, / > Orders, / > New arrivals, / > Sync history, / > New\n', said)
            self.assertIn('Also opened what is behind "Products", "New chat".', said)
            self.assertIn('Text that cannot be read: "Sync", "Whom do you want to write to?"', said)
            self.assertIn('Not pressed, because it may start something: "Sync", "签到".', said)
            self.assertNotIn('Not looked at yet', said)
            code, said = run(self.tmp, '--press', 'Sync', '--fresh', target=s.url)
            self.assertEqual(s.asked, [], said)

    def test_which_links_are_followed(self):
        leave = ['Sign out', 'Log out', 'Log-out', 'LOGOUT', 'Signout', 'Sign off', 'Log off', 'Log me out', 'Sign out of all devices', 'Ada Lovelace Sign out', 'End session', 'Delete', 'Delete my account', 'Remove', 'Unsubscribe', 'Deactivate', 'Cancel subscription', 'Cancel my plan',
                 'Close account', 'Disconnect', 'Revoke', 'Empty cart', 'Clear history', 'Leave team', '退出', '退出登录', '登出', '注销账号', '删除', '移除', '取消订阅', '退订', '停用', '关闭账号', '解除绑定', '清空', 'Abmelden', 'Se déconnecter', 'Cerrar sesión', 'ログアウト', '로그아웃']
        to = ['/logout', '/log_out', '/users/sign_out', '/auth/signOut', '/logoff.php', '/end-session', '/session/end', '/posts/5/delete', '/cart/remove/5', '/account/deactivate', '/me?action=logout', '/me?logout=1',
              '/#/logout', '/orders/3/cancel', '/users/ada/follow', '/lamps?add-to-cart=9']
        fine = ['Blog offers', 'Design outline', 'Catalog outdoor', 'Signage', 'Login', 'Sign in', 'Sign up', 'Checkout', 'Logs', 'Recently deleted', 'Removed items', 'Undelete', 'Weekend sessions', 'Sessions', 'Subscription', 'Subscriptions and plans', 'Cancel', 'Cancellation policy', 'Reset password',
                'How to delete your account', 'How do I sign out?', 'Leave feedback', 'Disconnected devices', 'Clear skies', 'Accounts', '最近删除', '已删除', '如何注销账号', '停用词', '订阅', '登录', '会话']
        go = ['/blog-outline', '/design-offers', '/changelog', '/catalog/outdoor', '/sessions', '/weekend-session', '/removed-items', '/signin', '/subscription/plans', '/me?sort=login', '/half%?x=100%', '/#/orders', '/blog/archive', '/docs/components/toggle', '/guides/deploy']
        press = ['🗑️', '🚪']  # buttons with only a picture
        make = ['New chat', 'New', '+ New', '+', 'Create project', 'Add task', 'Sync', 'Sync now', 'Refresh', 'Import', 'Export', 'Invite', 'Share', 'Join', 'Vote', 'Mark all as read', 'Check in', 'Connect wallet', '新建对话', '开启新对话', '添加', '同步', '刷新', '签到', '一键已读', '邀请好友', '更新数据']
        tabs = ['Orders', 'New arrivals', 'New releases', 'Newsletter', 'News', 'Add-ons', 'Sync history', 'Import settings', 'Marketing', 'Following', 'Likes', 'Shared', 'Invitations', 'Updates', 'Connect', 'Join us', 'Recently deleted', 'Blog offers', '最近删除', '首页', '收藏', '更新', '同步记录', '加入我们', '最新']
        icon = lambda h, inside, more='': f'<p><a href="{h}"{more}>{inside}</a></p>'
        bins = [icon('/i1', '<i class="fa fa-trash">&#xf1f8;</i>'), icon('/i2', '🗑️'), icon('/i3', '<svg class="lucide lucide-trash-2" width="9" height="9"></svg>'), icon('/i4', '<img src="/icons/trash.svg" width="9" height="9">'), icon('/i5', 'x', ' class="btn-remove"'), icon('/i6', 'Add to cart'), icon('/i7', '加入购物车')]
        good = [icon('/trash', '<i class="fa fa-trash"></i>'), icon('/mail/trash/', '🗑️'), icon('/j1', '<svg class="lucide lucide-house" width="9" height="9"></svg>'), icon('/j2', 'Orders', ' class="remove-underline"'), icon('/j3', 'A lamp for the desk<br>Add to cart'), icon('/j4', '<svg class="lucide lucide-trash" width="9" height="9"></svg> How we recycle')]
        links = [(t, f'/a{n}') for n, t in enumerate(leave)] + [('Page', h) for h in to], [(t, f'/b{n}') for n, t in enumerate(fine)] + [('Page', h) for h in go]
        html = '<!doctype html><meta charset="utf-8"><title>x</title><nav>' + ''.join(f'<button>{t}</button>' for t in leave) + '</nav>' + ''.join(f'<p><a href="{h}">{t}</a></p>' for some in links for t, h in some) + ''.join(bins + good)
        (self.tmp / 'index.html').write_text(html, encoding='utf-8')
        with Server(self.tmp) as s, browser.Browser() as b:
            t = browser.Tab(b)
            t.open(s.url)
            t.js(visit.PAGE + ';1')
            followed = {h for h, _ in t.js('__owl.links()')}
            self.assertEqual([x for x in links[0] if x[1] in followed], [], 'these must be left alone')
            self.assertEqual([x for x in links[1] if x[1] not in followed], [], 'these are pages like any other')
            self.assertEqual([h for h in sorted(followed) if h.startswith('/i')], [], 'a bin and nothing else')
            self.assertEqual({'/trash', '/mail/trash/', '/j1', '/j2', '/j3', '/j4'} - followed, set())
            self.assertEqual(t.js('[...document.querySelectorAll("nav button")].filter(b=>!__owl.risky(b)).map(b=>b.textContent)'), [])
            bar = lambda words, role='': t.js('((l,r)=>{const n=document.querySelector("nav");n.innerHTML="";const out=[];for(const w of l){n.innerHTML=`<button ${r}>${w}</button>`;if(__owl.tabs().length)out.push(w)}return out})(%s,%s)' % (json.dumps(words), json.dumps(role)))
            self.assertEqual(bar(press + make), [], 'these must not be pressed')
            self.assertEqual(bar(tabs), tabs, 'these are pages like any other')
            self.assertEqual(bar(['New', 'Import', 'Create account', '+', 'Add tab'], 'role="tab"'), ['New', 'Import', 'Create account'], 'a real tab only shows something')
            self.assertEqual(bar(['Orders'], 'data-confirm="Sure?"') + bar(['Orders'], 'hx-post="/x"'), [])

    def test_a_black_button_is_not_a_switch(self):
        with Server(HERE / 'pages/apps/shop') as s:
            code, said = run(self.tmp, target=s.url)
            self.assertEqual(s.asked, [], said)
            self.assertIn('no dark mode', said)

    def test_the_same_button_on_two_pages(self):
        """"More" opens a healthy menu on the first page and an ill one on the second. It was skipped there once."""
        code, said = run(self.app('twins'), '--workers', '1')
        self.assertEqual(code, 1, said)
        self.assertIn('after pressing "More"', said)
        self.assertIn('people.html', said)
        self.assertNotIn('Print this order', said)

    def test_a_sun_a_moon_and_a_part_further_down(self):
        """Two buttons without words: the moon has to be pressed. And what is mended inside of a scrolling area is seen in both pictures."""
        at = self.app('pair')
        code, said = run(at)
        self.assertIn('sets class="dark" on <html>', said)
        self.assertIn('This is the oldest letter', said)
        self.assertEqual((code, said.count('\n 2. ')), (1, 0), said)
        css = at / 'app.css'
        css.write_text(css.read_text(encoding='utf-8').replace('--text: #e8eaee;', '--text: #e8eaee; --note: #a3aab6;'), encoding='utf-8')
        code, said = run(at)
        self.assertEqual(code, 0, said)
        self.assertIn('1 fixed, 0 left, 0 new', said)
        now = json.loads((at / 'owlight/data/now.json').read_text(encoding='utf-8'))['results'][0]
        self.assertTrue([s for s in now['light']['shots'] if s.startswith('part')] and [s for s in now['dark']['shots'] if s.startswith('part')])

    def test_a_picture_that_comes_late(self):
        with Server(HERE / 'pages/apps/late', slow=1.2) as s:
            code, said = run(self.tmp, target=s.url)
            self.assertEqual(code, 0, said)

    def test_behind_a_sign_in(self):
        os.environ['OWLIGHT_TEST'] = '1'  # no window
        with Server(HERE / 'pages/apps/door') as s:
            code, said = run(self.tmp, target=s.url)
            self.assertIn('This is a sign-in page', said)
            self.assertIn('never ask for the password', said)
            code, said = run(self.tmp, target=s.url + '?somebody', do='signin')
            self.assertEqual(code, 0, said)
            code, said = run(self.tmp, '--fresh', target=s.url)
            self.assertIn('Nobody has written to you', said)
            self.assertEqual(code, 1, said)
            code, said = run(self.tmp, target=None, do='forget')
            self.assertIn('The session is deleted', said)
            self.assertIn('There is no session', run(self.tmp, target=None, do='forget')[1])

    def test_what_is_meant_so_can_be_left(self):
        """It is not mended, so it does not count as fixed either."""
        at = self.app('many')
        run(at)
        for more in (['--leave', '1'], []):
            code, said = run(at, *more)
            self.assertIn('1 thing to fix', said)
            self.assertIn('that you said are fine', said)
            self.assertIn(': 0 fixed, 1 left, 0 new.', said)

    def test_more_pages_the_next_time(self):
        """"Raise --most", it said, and then the next visit looked at the same pages again, and did not even name the others."""
        at = self.tmp / 'app'
        at.mkdir()
        page = lambda title, more: f'<!doctype html><html lang="en"><head><meta charset="utf-8"><title>{title}</title><link rel="stylesheet" href="app.css"></head><body><h1>{title}</h1>{more}</body></html>'
        names = ['Lamps', 'Chairs', 'Tables', 'Beds']
        css = ':root { color-scheme: light dark; } body { background: light-dark(#fff, #111318); color: light-dark(#1f2937, #e5e7eb); } a { color: inherit; }\n.last { color: %s; }\n'
        (at / 'app.css').write_text(css % '#26303f', encoding='utf-8')
        (at / 'index.html').write_text(page('Home', ''.join(f'<p><a href="{n.lower()}.html">{n}</a></p>' for n in names) + '<p><a href="away.html">Away</a></p>'), encoding='utf-8')
        for n in names: (at / f'{n.lower()}.html').write_text(page(n, '<p class="last">Only at the very end</p>' if n == 'Beds' else '<p>Nothing else</p>'), encoding='utf-8')
        code, said = run(at, '--most', '2')
        self.assertEqual(code, 0, said)
        self.assertIn('Not looked at yet: /chairs.html, /tables.html, /beds.html, /away.html. To look at them as well: --most 10. Only at some: --pages /chairs.html,', said)
        code, said = run(at)  # the same pages, and it says again what is missing
        self.assertIn('Opened 2 pages', said)
        self.assertIn('Not looked at yet: /chairs.html, /tables.html, /beds.html, /away.html.', said)
        code, said = run(at, '--most', '10')
        self.assertEqual(code, 1, said)
        self.assertIn('Opened 5 pages', said)
        self.assertIn('0 fixed, 1 left, 0 new.', said)
        self.assertIn('Not opened: /away.html (it answers 404)', said)
        self.assertNotIn('Not looked at yet', said)
        (at / 'app.css').write_text(css % 'inherit', encoding='utf-8')
        code, said = run(at)  # from now on they belong to it
        self.assertEqual(code, 0, said)
        self.assertIn('Opened 5 pages', said)
        self.assertIn('1 fixed, 0 left, 0 new.', said)
        self.assertIn('Not opened: /away.html (it answers 404)', said)
        self.assertIn('Only at the very end', (at / 'owlight/before-after.html').read_text(encoding='utf-8'))

    def test_on_a_phone(self):
        at = self.app('many')
        code, said = run(at, '--phone')
        self.assertEqual(code, 1, said)
        self.assertTrue((at / 'owlight-phone/dark.png').exists())
        self.assertFalse((at / 'owlight').exists())

    def test_a_browser_that_goes_away_at_the_start(self):
        """As a Chrome does that has just been updated."""
        real, gone, b = browser.Wire, [], browser.Browser.__new__(browser.Browser)

        class Lost(real):
            def ask(self, method, wait=30, **more):
                if not gone: gone.append(1); b.proc.kill(); b.proc.wait()
                return super().ask(method, wait, **more)
        browser.Wire = Lost
        try: b.__init__(); self.assertTrue(b.context()); b.close()
        finally: browser.Wire = real
        self.assertFalse(Path(b.folder).exists())

    def test_told_how(self):
        at = self.app('views-sick')
        code, said = run(at, '--dark', 'class:dark')
        self.assertIn('It was switched on by hand here', said)
        code, said = run(at, '--dark', 'click:darkmode', '--fresh')
        self.assertIn('The dark comes from the button', said)


if __name__ == '__main__': unittest.main()
