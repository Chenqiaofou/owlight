"""Which way of taking pictures works on this computer? Ten pictures each, with one tab and with three at once: python tests/probe.py

Not part of the tests. It was written because no picture ever arrived on Windows and Linux when several tabs were open.
"""
import contextlib
import os
import platform
import subprocess
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / 'skills/owlight/scripts'))
import browser  # noqa: E402

PAGE = 'data:text/html,<body style="font:40px sans-serif"><p id=a>hello</p><p style="background:linear-gradient(red,blue)">and more</p>'
AWAKE = ('--disable-backgrounding-occluded-windows', '--disable-renderer-backgrounding', '--disable-background-timer-throttling')
END, WAIT, SHOTS = time.time() + 110, 4, 10

#       name                                          window  context front  lock   flags  again
WAYS = [('0  as in 0.1.0: tabs of one window',        False,  False,  False, False, False, False),
        ('9  the mend: 2a + front + 3',               True,   False,  True,  False, True,  False),
        ('1  front first, one at a time',             False,  False,  True,  True,  False, False),
        ('2a a window for every tab',                 True,   False,  False, False, False, False),
        ('2b a context for every tab',                False,  True,   False, False, False, False),
        ('3  flags against sleeping only',            False,  False,  False, False, True,  False),
        ('4  4 s, then front, then once more',        False,  False,  False, False, False, True),
        ('1+3 front, one at a time, flags',           False,  False,  True,  True,  True,  False)]


def start(flags):
    """The browser the way owlight starts it, with or without the flags against sleeping."""
    real = subprocess.Popen

    def popen(cmd, **more):
        if not flags: cmd = [x.replace('CalculateNativeWinOcclusion,', '') for x in cmd if x not in AWAKE]
        return real(cmd, **more)
    browser.subprocess.Popen = popen
    try: return browser.Browser()
    finally: browser.subprocess.Popen = real


def tab(b, context, window):
    b.visible = not window  # a visible browser gets no window of its own for a tab
    try: return browser.Tab(b, context)
    finally: b.visible = False


def way(tabs, window, context, front, lock, flags, again):
    with start(flags) as b:
        shared, turn, out = b.context(), threading.Lock(), {}
        some = [tab(b, b.context() if context else shared, window) for _ in range(tabs)]
        for t in some: t.open(PAGE)

        def shot(t):
            if front: t.ask('Page.bringToFront', wait=WAIT)
            t.ask('Page.captureScreenshot', wait=WAIT, format='png')

        def work(n, t):
            good, slow = 0, 0.
            for k in range(SHOTS):
                if k - good >= 2 or time.time() > END: break  # it will not get better
                began = time.time()
                try:
                    t.js(f'a.textContent="{k}"')
                    with turn if lock else contextlib.nullcontext():
                        try: shot(t)
                        except browser.NoAnswer:
                            if not again: raise
                            t.ask('Page.bringToFront', wait=WAIT); shot(t)
                    good += 1
                except browser.Gone: pass
                slow = max(slow, time.time() - began)
            out[n] = good, slow
        began = time.time()
        threads = [threading.Thread(target=work, args=x) for x in enumerate(some)]
        for t in threads: t.start()
        for t in threads: t.join()
        windows = len({b.ask('Browser.getWindowForTarget', targetId=t.target)['windowId'] for t in some})
        return f'{" ".join(str(out[n][0]) + "/" + str(SHOTS) for n in range(tabs)):<18} slowest {max(x[1] for x in out.values()):.1f} s, all {time.time() - began:.1f} s, {windows} window{"s" * (windows > 1)}'


def main():
    rows = []

    def say(s): rows.append(s); print(s, flush=True)
    with browser.Browser() as b: v = b.ask('Browser.getVersion')['product']
    say(f'{platform.platform()}, {os.cpu_count()} cores, Python {platform.python_version()}, {v}')
    for name, *how in WAYS:
        for tabs in (1, 3):
            if time.time() > END - 8: say(f'{name:<40} {tabs} tab{"s" * (tabs > 1)}  no time left'); continue
            try: got = way(tabs, *how)
            except (browser.Gone, browser.NotSeen, OSError) as e: got = f'{type(e).__name__}: {e}'
            say(f'{name:<40} {tabs} tab{"s" if tabs > 1 else " "} {got}')
    if os.environ.get('GITHUB_ACTIONS'): print('::notice title=probe::' + '%0A'.join(r.replace('%', '%25') for r in rows))


if __name__ == '__main__': main()
