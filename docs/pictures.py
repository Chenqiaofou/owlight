"""The small pictures in the README: one for each kind of fault, before on the left and after on the right.

    python3 docs/pictures.py
"""
import base64
import html
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / 'skills/owlight/scripts'))
from browser import Browser, Tab  # noqa: E402

BASE = '''*{box-sizing:border-box}body{margin:0;display:flex;width:360px;height:180px;font:14px/1.45 -apple-system,"Segoe UI",system-ui,sans-serif;color:#eceef1}
.p{width:180px;height:180px;background:#131519;position:relative;display:grid;place-content:center;justify-items:center;gap:8px;overflow:hidden}
.p+.p{border-left:2px solid #6b7280}.p.after{background:#131519}h4{margin:0;font-size:16px}small{font-size:12px;color:#a3a9b4}
.c{background:#1e2127;border:1px solid #333842;border-radius:10px;padding:12px 14px;width:140px}'''

SCENES = {
    'text': ('<h4>Your trip</h4><div class=t>Leaves at nine,<br>platform four</div>', '.t{color:#3a3f48;text-align:center}', '.t{color:#a9afba;text-align:center}'),
    'icon': ('<div class=r><svg width=34 height=34 viewBox="0 0 24 24" fill=none stroke-width=1.800 stroke-linecap=round><path d="M12 4a5 5 0 0 0-5 5c0 5-2 6-2 7h14c0-1-2-2-2-7a5 5 0 0 0-5-5zM10 19a2 2 0 0 0 4 0"/></svg><svg width=34 height=34 viewBox="0 0 24 24" fill=none stroke-width=1.800 stroke-linecap=round><circle cx=11 cy=11 r=6 /><path d="M16 16l4 4"/></svg></div>', 'svg{stroke:#23272e}.r{display:flex;gap:18px}', 'svg{stroke:#eceef1}.r{display:flex;gap:18px}'),
    'popup': ('<div class=m><div>Rename</div><div>Copy link</div><div>Move to…</div></div>', '.m{background:#fff;color:#d9dce1;border-radius:10px;padding:8px 14px;width:130px;line-height:2}', '.m{background:#262a32;color:#eceef1;border:1px solid #3b414d;border-radius:10px;padding:8px 14px;width:130px;line-height:2}'),
    'field': ('<small style="justify-self:start">Name</small><div class=f>Ada</div><div class=f><i>Search</i></div>', '.f{background:#fff;color:#e4e6ea;width:136px;border-radius:7px;padding:6px 10px}i{color:#eef0f2;font-style:normal}', '.f{background:#22262d;color:#eceef1;border:1px solid #444b58;width:136px;border-radius:7px;padding:6px 10px}i{color:#9aa1ad;font-style:normal}'),
    'border': ('<div class=l>Milk</div><div class=l>Bread</div><div class=l>Pears</div>', '.p{gap:0}.l{width:130px;padding:8px 2px;border-bottom:1px solid #16181d}', '.p{gap:0}.l{width:130px;padding:8px 2px;border-bottom:1px solid #3a404b}'),
    'shadow': ('<div class=c><b>Friday</b><br><small>Two meetings</small></div>', '.c{background:#131519;border-color:transparent;box-shadow:0 6px 18px #000}', '.c{background:#22262d;border-color:#363c47}'),
    'logo': ('<svg width=112 height=34 viewBox="0 0 112 34"><circle cx=16 cy=17 r=12 fill="#ff7a45"/><path d="M12 17a4 4 0 0 0 8 0" stroke="#fff" stroke-width=2.500 fill=none /><text x=36 y=24 font-size=20 font-weight=700 class=w>Marlo</text></svg>', '.w{fill:#1b1e24}', '.w{fill:#f4f5f7}'),
    'chart': ('<svg width=140 height=104><g class=g stroke-width=1><path d="M0 24h140M0 52h140M0 80h140"/></g><g fill="#5b9dff"><rect x=10 y=40 width=18 height=40 rx=3 /><rect x=46 y=24 width=18 height=56 rx=3 /><rect x=82 y=50 width=18 height=30 rx=3 /><rect x=116 y=14 width=18 height=66 rx=3 /></g><g class=n font-size=11><text x=9 y=98>Jan</text><text x=44 y=98>Feb</text><text x=80 y=98>Mar</text><text x=114 y=98>Apr</text></g></svg>', '.g{stroke:#1a1d22}.n{fill:#30353d}', '.g{stroke:#343a44}.n{fill:#b0b6c1}'),
    'code': ('<pre><b>const</b> tea = <i>"mint"</i>\npour(tea)</pre>', 'pre{margin:0;background:#f6f8fa;color:#d0d5dc;font:12px/1.7 ui-monospace,Menlo,Consolas,monospace;padding:12px;border-radius:8px}b{color:#cf222e;font-weight:400}i{color:#b8c7dc;font-style:normal}', 'pre{margin:0;background:#20242b;color:#e4e7ec;font:12px/1.7 ui-monospace,Menlo,Consolas,monospace;padding:12px;border-radius:8px}b{color:#ff8f87;font-weight:400}i{color:#9fd0ff;font-style:normal}'),
    'focus': ('<div class="b on">Reply</div><div class=b>Forward</div>', '.b{background:#262a32;border-radius:8px;padding:7px 0;width:110px;text-align:center}.on{outline:2px solid #1b2230;outline-offset:3px}', '.b{background:#262a32;border-radius:8px;padding:7px 0;width:110px;text-align:center}.on{outline:2px solid #6cabff;outline-offset:3px}'),
    'chosen': ('<div class=s><span class=on>Day</span><span>Week</span><span>Year</span></div>', '.s{display:flex;background:#1e2127;border-radius:9px;padding:3px}span{padding:5px 11px;border-radius:7px;color:#c6cbd4}.on{background:#1f2228}', '.s{display:flex;background:#1e2127;border-radius:9px;padding:3px}span{padding:5px 11px;border-radius:7px;color:#a9afba}.on{background:#3d4451;color:#fff}'),
    'flash': ('<div class=x></div><div class=x></div><div class="x z"></div><small>as it opens</small>', '.p{grid-template-columns:repeat(3,42px);gap:8px}.x{width:42px;height:68px;border-radius:7px;background:#fff}.z{background:#23272f;border:1px solid #3a404b}small{grid-column:1/4}', '.p{grid-template-columns:repeat(3,42px);gap:8px}.x{width:42px;height:68px;border-radius:7px;background:#23272f;border:1px solid #3a404b}small{grid-column:1/4}'),
}


def scoped(css, side): return ''.join(f'.{side}{r.strip()}}}' if r.strip().startswith('.p{') else f'.{side} ' + r.strip().split('{')[0].replace(',', f',.{side} ') + '{' + r.split('{', 1)[1] + '}' for r in css.split('}') if r.strip())


if __name__ == '__main__':
    out = HERE / 'kinds'
    out.mkdir(exist_ok=True)
    with Browser() as b:
        t = Tab(b, None, (360, 180))
        for name, (body, ill, well) in SCENES.items():
            doc = f'<!doctype html><meta charset=utf-8><style>{BASE}{scoped(ill, "before")}{scoped(well, "after")}</style><div class="p before">{body}</div><div class="p after">{body}</div>'
            t.js(f'document.open();document.write({__import__("json").dumps(doc)});document.close();1')
            (out / f'{name}.webp').write_bytes(base64.b64decode(t.shot(clip=(0, 0, 360, 180), scale=2, fmt='webp', quality=88)))
        cells = ''.join(f'<figure><img width=360 src="data:image/webp;base64,{base64.b64encode((out / f"{n}.webp").read_bytes()).decode()}"><figcaption>{html.escape(n)}</figcaption></figure>' for n in SCENES)
        if len(sys.argv) > 1:  # all of them on one sheet, to look at
            s = Tab(b, None, (1180, 900))
            s.js(f'document.open();document.write({__import__("json").dumps("<style>body{display:grid;grid-template-columns:repeat(3,370px);font:14px sans-serif}figure{margin:6px}</style>" + cells)});document.close();Promise.all([...document.images].map(i=>i.decode())).then(()=>1)')
            Path(sys.argv[1]).write_bytes(base64.b64decode(s.shot()))
    print(f'{len(SCENES)} pictures in {out}')
