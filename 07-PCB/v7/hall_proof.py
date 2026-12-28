#!/usr/bin/env python3
"""只读 gerber/ 里的下单文件, 逐颗检查霍尔三个脚的去向, 并画 霍尔接线说明.png。依赖 matplotlib"""
import json, math, os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(H, '..', 'tools'))
import gerber_check as g
D = sys.argv[1] if len(sys.argv) > 1 else os.path.join(H, 'gerber')
top, gnd, pwr = (g.parse_layer(os.path.join(D, f)) for f in g.LAYERS[:3])
vias = [tuple(map(float, m)) for m in re.findall(r'X([\d.-]+)Y([\d.-]+)', open(os.path.join(D, 'Drill_PTH_Through_Via.DRL')).read())]
P = json.load(open(os.path.join(D, 'FlyingProbeTesting.json')))['pins']['rows']
pins = {r[1]: (r[2] * g.MIL, r[3] * g.MIL, r[6]) for r in P if re.match(r'H\d\d', r[1])}
halls = sorted({k.split('_')[0] for k in pins}); bad = []; way = {}
for h in halls:
    for n, own, other, name in (('1', pwr, gnd, '3V3'), ('2', gnd, pwr, 'GND')):
        x, y, net = pins[f'{h}_{n}']; ok = None
        for s in top[0]:                                  # 从焊盘出发的铜线, 另一头必须落在孔上
            for a, b in ((s[:2], s[2:4]), (s[2:4], s[:2])):
                if math.hypot(a[0] - x, a[1] - y) < .05:
                    for v in vias:
                        if math.hypot(b[0] - v[0], b[1] - v[1]) < .05 and own[2][0].has(*v) and not other[2][0].has(*v): ok = v
        if net != name or not ok: bad.append(f'{h}.{n}')
        way[h, n] = ok
    x, y, _ = pins[f'{h}_3']
    if not any(math.hypot(e[0] - x, e[1] - y) < .3 for s in top[0] for e in (s[:2], s[2:4])): bad.append(f'{h}.3')
print(f'霍尔 {len(halls)} 颗: 电源脚→铜线→孔→3V3 整层, 地脚→铜线→孔→GND 整层, 信号脚→走线')
print('有问题的脚:', bad or '无')
if len(sys.argv) > 1: sys.exit(bool(bad))
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle
plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Hiragino Sans GB', 'Arial Unicode MS']
f, (a, b) = plt.subplots(1, 2, figsize=(16, 7.5)); h = 'H22'; X, Y = [sum(pins[f'{h}_{n}'][i] for n in '123') / 3 for i in (0, 1)]
col = {'1': '#e5484d', '2': '#3b82f6', '3': '#e8b93a'}; txt = {'1': '电源脚 3V3', '2': '地脚 GND', '3': '信号脚'}
a.set_facecolor('#0b5d3b')
for s in top[0]: a.plot([s[0], s[2]], [s[1], s[3]], color='#7fe0ae', lw=s[4] * 2 * 62, solid_capstyle='round', zorder=1)
for n in '123':
    x, y, _ = pins[f'{h}_{n}']; q = min(top[1], key=lambda q: math.hypot(q[0] - x, q[1] - y))
    a.add_patch(Rectangle((x - q[2], y - q[3]), 2 * q[2], 2 * q[3], color=col[n], zorder=2)); a.text(x, y, txt[n], ha='center', va='center', fontsize=11, color='w' if n != '3' else 'k', zorder=5)
    if n != '3':
        v = way[h, n]; a.add_patch(Circle(v, .3, color=col[n], zorder=3)); a.add_patch(Circle(v, .15, color='k', zorder=4))
        a.annotate('孔：通到里面的\n' + ('3V3 整层铜' if n == '1' else 'GND 整层铜'), v, (v[0] + (-1.2 if v[0] < X else 0.4), v[1] + (1.3 if v[1] >= Y else -1.5)), color='w', fontsize=12, ha='center', arrowprops=dict(arrowstyle='->', color='w'), zorder=6)
a.set_xlim(X - 4.2, X + 4.2); a.set_ylim(Y - 3.4, Y + 3.4); a.set_aspect('equal'); a.set_xticks([]); a.set_yticks([]); a.set_title(f'俯视放大：{h} 一颗霍尔（取自下单文件）', fontsize=15)
b.axis('off'); b.set_xlim(0, 10); b.set_ylim(-.6, 7); b.set_title('侧面剖开看（示意）', fontsize=15)
for y, t, c in ((5, '第 1 层  正面：信号线、焊盘', '#7fe0ae'), (3.6, '第 2 层  整张铜 = GND 地', '#3b82f6'), (2.2, '第 3 层  整张铜 = 3V3 电源', '#e5484d'), (.8, '第 4 层  背面：总线、芯片', '#7fe0ae')):
    thin = c == '#7fe0ae'
    if thin: b.add_patch(Rectangle((.3, y), 9.4, .06, color='#cfd8d3'))
    else: b.add_patch(Rectangle((.3, y - .1), 9.4, .25, color=c))
    b.text(9.7, y + .25, t, ha='right', fontsize=12)
b.add_patch(Rectangle((2.3, 5.5), 2.4, .8, color='#333')); b.text(3.5, 5.9, '霍尔', color='w', ha='center', va='center', fontsize=13)
for x, c, y, o in ((1.6, '#3b82f6', 3.6, 2.2), (5.2, '#e5484d', 2.2, 3.6)):
    b.add_patch(Rectangle((x - .32, o - .15), .64, .35, color='w'))
    b.add_patch(Rectangle((x - .1, .8), .2, 4.3, color='#b98a2f')); b.plot([x], [y + .02], 'o', color='#b98a2f', ms=15); b.plot([2.4 if x < 3 else 4.6, x], [5.12, 5.12], color=c, lw=6)
b.text(1.6, .25, '地脚的孔\n只碰第 2 层', ha='center', va='center', fontsize=11); b.text(5.2, .25, '电源脚的孔\n只碰第 3 层', ha='center', va='center', fontsize=11)
plt.tight_layout(); plt.savefig(os.path.join(H, '霍尔接线说明.png'), dpi=95)
sys.exit(bool(bad))
