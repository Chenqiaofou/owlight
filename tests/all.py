"""Run every test, a few at a time, each in a process of its own: python3 tests/all.py"""
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
apps = re.split(r'^class Apps', (HERE / 'test_pages.py').read_text(encoding='utf-8'), flags=re.M)[1]
names = ['test_pages.Pages', 'test_words', *(f'test_pages.Apps.{n}' for n in re.findall(r'def (test_\w+)', apps))]


def one(name):
    t = time.time()
    p = subprocess.run([sys.executable, '-m', 'unittest', name], cwd=HERE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    return name, p.returncode, p.stdout.decode('utf-8', 'replace'), time.time() - t


bad = []
with ThreadPoolExecutor(max(2, min(5, (os.cpu_count() or 2) // 2))) as pool:
    for name, code, said, t in pool.map(one, names):
        print(f'{"ok  " if not code else "FAIL"} {name} ({t:.0f} s) {said.strip().splitlines()[-1] if said.strip() else ""}', flush=True)
        if code: bad.append((name, said))
for name, said in bad: print(f'\n==== {name}\n{said}')
sys.exit(bool(bad))
