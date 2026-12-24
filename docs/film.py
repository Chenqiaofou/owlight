"""The film at the top of the README, made with followshot (https://github.com/Chenqiaofou/followshot).

    python3 path/to/followshot/scripts/followshot.py docs/film.py
"""
from pathlib import Path

from followshot import Film

HERE = Path(__file__).resolve().parent
RED, GREEN, W, H = '#FF453A', '#30B36B', 780, 404

LIGHT = dict(page='#F6F7F5', top='#FFFFFF', card='#FFFFFF', line='#DFE2DC', ink='#1E2420', soft='#667069', chosen='#E8EEE7', leaf='#2E9E63', field='#FFFFFF', bar='#2E9E63')
DARK = dict(page='#121513', top='#191D1A', card='#1D221E', line='#303731', ink='#EDF1ED', soft='#A3ADA5', chosen='#2A312B', leaf='#46C685', field='#252B26', bar='#46C685')
LEAF = 'M13 1C2 7 1 18 13 25 25 18 24 7 13 1Z'
BELL = 'M10 2a6 6 0 0 0-6 6c0 6-2.500 7-2.500 8h17c0-1-2.500-2-2.500-8a6 6 0 0 0-6-6zM8 19.500a2.200 2.200 0 0 0 4 0'


def film(lang='en'):
    t = (lambda en, zh: zh) if lang == 'zh' else (lambda en, zh: en)
    f = Film('owlight', t('Turn the lights off, and still see everything.', '关了灯，也什么都看得见。'), accent=('#B45F06', '#F2A541'), logo='moon', lang=lang)
    days = t(['Mon', 'Tue', 'Wed', 'Thu', 'Fri', 'Sat', 'Sun'], ['一', '二', '三', '四', '五', '六', '日'])

    # ---- the parts of the app that get lost in the dark. Each can be drawn in any colours
    def bell(on, ink): return on.path(676, 16, BELL, 'none', ink, 1.800, 20, 22)
    def words(on, ink): return on.text(28, 124, t('Two plants are thirsty today.', '今天有两盆花渴了。'), 15, ink)

    def plant(on, i, back, ink, soft, leaf, line):
        card = on.add(28 + i * 246, 146, 232, 96)
        card.rect(0, 0, 232, 96, 14, back, line, 1)
        card.circle(40, 48, 22, leaf)
        card.path(27, 35, LEAF, '#FFFFFF', w=26, h=26)
        card.text(76, 43, t(['Monstera', 'Basil', 'Snake plant'], ['龟背竹', '罗勒', '虎尾兰'])[i], 16, ink, 650)
        card.text(76, 65, t(['Water today', 'Water today', 'In four days'], ['今天浇水', '今天浇水', '还有四天'])[i], 13, soft)
        return card

    def names(on, ink):
        row = on.add(28, 256, 478, 126)
        for i, d in enumerate(days): row.text(48 + i * 64, 112, d, 12, ink, align='center')
        return row

    def note(on, back, ink, line):
        box = on.add(536, 296, 200, 38)
        box.rect(0, 0, 200, 38, 9, back, line, 1)
        box.text(12, 24, t('New soil on Friday', '周五换新土'), 14, ink)
        return box

    def app(c, whole):
        """The window without the parts above, or with all of them."""
        w = f.add(0, 0, W, H)
        w.rect(0, 0, W, H, 16, c['page'], c['line'], 1)
        w.path(0, 0, f'M16 0H{W - 16}A16 16 0 0 1 {W} 16V52H0V16A16 16 0 0 1 16 0Z', c['top'], w=W, h=52)
        w.line(0, 52, W, 52, c['line'], 1)
        w.path(26, 13, LEAF, c['leaf'], w=26, h=26)
        w.text(60, 33, 'Tend', 18, c['ink'], 700)
        w.rect(128, 12, t(72, 62), 28, 8, c['chosen'])
        w.text(t(164, 159), 31, t('Plants', '植物'), 14, c['ink'], 600, align='center')
        w.text(t(216, 208), 31, t('Calendar', '日历'), 14, c['soft'])
        w.path(722, 14, 'M17 12.800A8.500 8.500 0 1 1 8.500 4a6.800 6.800 0 0 0 8.500 8.800z', 'none', c['ink'], 1.800, 24, 24)
        w.text(28, 98, t('Good evening', '晚上好'), 25, c['ink'], 700)
        for i in (0, 2): plant(w, i, c['card'], c['ink'], c['soft'], c['leaf'], c['line'])
        w.rect(28, 256, 478, 126, 14, c['card'], c['line'], 1)
        for i, v in enumerate((46, 70, 30, 58, 78, 40, 64)): w.rect(62 + i * 64, 350 - v, 28, v, 6, c['bar'])
        w.rect(520, 256, 232, 126, 14, c['card'], c['line'], 1)
        w.text(536, 284, t('Notes', '备忘'), 14, c['ink'], 650)
        w.text(536, 362, t('Saved by itself', '自动保存'), 12, c['soft'])
        if whole: bell(w, c['ink']); words(w, c['soft']); plant(w, 1, c['card'], c['ink'], c['soft'], c['leaf'], c['line']); names(w, c['soft']); note(w, c['field'], c['ink'], c['line'])
        return w

    # ---- dark, then what is wrong in it, then what is right, and the light app on top of it all
    d, base = DARK, app(DARK, False)
    ill = [bell(base, '#262C28'), words(base, '#343C36'), plant(base, 1, '#FFFFFF', '#E9EDE9', '#DDE3DD', d['leaf'], '#DFE2DC'), names(base, '#2F3631'), note(base, '#FFFFFF', '#EDF1ED', '#DFE2DC')]
    well = [bell(base, d['ink']), words(base, d['soft']), plant(base, 1, d['card'], d['ink'], d['soft'], d['leaf'], d['line']), names(base, d['soft']), note(base, d['field'], d['ink'], d['line'])]
    boxes = [(666, 8, 40, 38), (20, 104, t(222, 158), 30), (268, 140, 244, 108), (48, 352, 442, 24), (530, 290, 212, 50)]
    said = ['1.2:1', '1.6:1', '1.2:1', 'Chart.jsx:12', 'app.css:41']
    day = app(LIGHT, True)
    switch = f.add(714, 8, 40, 38)

    # ---- the film
    f.page(t('It looked fine by day.', '白天看着好好的。'))
    day.show('fade')
    for x in well: x.hide(delay=.4)
    for x in ill: x.show('fade', delay=.4)
    f.wait(1.500)
    f.page(t('Then somebody turned it dark.', '一切到深色……'))
    f.click(switch, at=(.5, .5), still=True)
    day.hide(delay=.1)
    f.wait(2.200)

    f.page(t('owlight finds what nobody can see.', 'owlight 把看不见的都找出来。'))
    f.point(switch, at=(3, 4), still=True)
    rings = []
    for i, (x, y, w, h) in enumerate(boxes):
        see = {0: (500, 0, 280, 134), 1: (0, 70, 372, 178), 2: (190, 84, 400, 192), 3: (0, 190, 520, 214), 4: (420, 210, 360, 172)}[i]
        if i == 3: f.page(t('And names the line that does it.', '连是哪一行代码都告诉你。'))
        f.look(see, time=.7)
        g = f.add(x, y, w, h)
        g.rect(0, 0, w, h, 10, 'none', RED, 2.500)
        g.circle(0, 0, 12, RED); g.text(0, 5, str(i + 1), 14, '#FFFFFF', 700, align='center')
        wide, low = (50 if i < 3 else 96 if i == 3 else 84), h - 11 if i else h + 6
        g.rect(w - wide + 8, low, wide, 22, 11, RED); g.text(w - wide / 2 + 8, low + 16, said[i], 13, '#FFFFFF', 650, align='center')
        rings.append(g.show('pop', delay=.55))
        f.wait(1.250)
    f.home()
    f.wait(1.200)

    f.page(t('Your agent mends them, one by one.', 'AI 一个一个修好。'))
    for i, (x, y, w, h) in enumerate(boxes):
        at = .2 + i * .75
        rings[i].hide('fade', delay=at)
        glow = f.rect(x, y, w, h, 10, 'none', GREEN, 2.500).show('fade', delay=at)
        glow.hide(delay=at + .9)
        ill[i].hide(delay=at); well[i].show('fade', delay=at)
    f.wait(5)

    f.page(t('Then it measures again: nothing left.', '再量一遍：一个不剩。'))
    done = f.notice(W / 2 - 150, 150, t('5 found, 5 fixed', '找到 5 处，修好 5 处'), t('The light theme is as it was', '浅色和原来一模一样'), icon='check').show('slide', delay=.3)
    f.wait(2.400)
    done.hide()
    f.wait(.600)
    return f


if __name__ == '__main__':
    film().save(HERE / 'film')
    film('zh').save(HERE / 'film-zh')
