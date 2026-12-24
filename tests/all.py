"""Run every test, a few at a time, each in a process of its own: python3 tests/all.py"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
_, pictures, apps = re.split(r'^class (?:Pictures|Apps)\b', (HERE / 'test_pages.py').read_text(encoding='utf-8'), flags=re.M)
first = 'test_pages.Pictures.test_a_window_for_every_tab'  # when the browser gives no pictures here, nothing else can work either
names = ['test_pages.Pages', 'test_words', *(f'test_pages.{c}.{n}' for c, part in (('Pictures', pictures), ('Apps', apps)) for n in re.findall(r'def (test_\w+)', part))]
names.remove(first)


def one(name):
    t = time.time()
    try: p = subprocess.run([sys.executable, '-m', 'unittest', name], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=300)
    except subprocess.TimeoutExpired as e: return name, 1, (e.stdout or b'').decode('utf-8', 'replace') + '\nit did not end in 300 s', 300
    return name, p.returncode, p.stdout.decode('utf-8', 'replace'), time.time() - t


def tell(name, code, said, t):
    print(f'{"ok  " if not code else "FAIL"} {name} ({t:.0f} s) {said.strip().splitlines()[-1] if said.strip() else ""}', flush=True)
    if code: bad.append((name, said))


bad = []
tell(*one(first))
if bad: names = []
with ThreadPoolExecutor(max(2, min(5, (os.cpu_count() or 2) // 2))) as pool:
    for got in pool.map(one, names): tell(*got)
for name, said in bad: print(f'\n==== {name}\n{said}')
if os.environ.get('GITHUB_ACTIONS'):  # so that it can be read on the page of the run, without the whole log
    for name, said in bad[:9]: print(f'::error title={name}::' + '\n'.join(said.strip().splitlines()[-25:])[-3000:].replace('%', '%25').replace('\r', '').replace('\n', '%0A'))
sys.exit(bool(bad))
