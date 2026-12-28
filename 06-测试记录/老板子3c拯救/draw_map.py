#!/usr/bin/env python3
"""老板子 3c 飞线图: 坐标直接取自 3c 下单文件。依赖 matplotlib"""
import json, os
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Hiragino Sans GB', 'Arial Unicode MS']
H = os.path.dirname(os.path.abspath(__file__)); M = .0254
P = {}; ALL = json.load(open(os.path.join(H, '../../07-PCB/output/gerber_3c/JLC-Order/FlyingProbeTesting.json')))['pins']['rows']
for r in ALL: P.setdefault(r[1], (r[2] * M, r[3] * M, r[6], r[9] * M, r[10] * M, r[13]))
G, R, Y, K = '#2f7df6', '#ef4444', '#f5b301', '#22c55e'
A = [('G1', 'J2_3', 'U2_1', G), ('G2', 'U2_1', 'C_V1_2', G), ('G3', 'C_V1_2', 'C_V2_2', G), ('G4', 'U2_1', 'C_IN2_1', G), ('G5', 'C_IN2_1', 'C_IN1_1', G), ('G6', 'J3_4', 'R_CC1_2', G), ('G7', 'R_CC1_2', 'R_CC2_2', G),
     ('R1', 'U2_2', 'J2_1', R), ('R2', 'U2_2', 'C_V2_1', R), ('R3', 'C_V2_1', 'C_V1_1', R)]
B = [('G8', 'J3_4', 'C_EN_2', G), ('G9', 'C_EN_2', 'C_M2_2', G), ('G10', 'C_M2_2', 'C_M1_2', G), ('G11', 'C_EN_2', 'U1_1', G), ('R4', 'J3_3', 'R_EN_2', R), ('R5', 'R_EN_2', 'C_M1_1', R), ('R6', 'C_M1_1', 'C_M2_1', R), ('R7', 'C_M2_1', 'U1_2', R), ('Y1', 'U109_3', 'U1_4', Y)]
C = [(f'M{i}', f'U10{i}_16', f'U10{i + 1}_16', R) for i in range(1, 9)] + [('M9', 'U102_16', 'J2_1', R)] + [(f'N{i}', f'U10{i}_8', f'U10{i + 1}_7', G) for i in range(1, 9)] + [('N9', 'U105_8', 'J2_3', G)]
E_ = [(f'P{i}', f'H0{i}_1', f'H0{i + 1}_1', R) for i in range(1, 8)] + [('P8', 'H03_1', 'U103_16', R)] + [(f'Q{i}', f'H0{i}_2', f'H0{i + 1}_2', G) for i in range(1, 8)] + [('Q8', 'H03_2', 'U103_7', G)]
def base(a, box, lab):
    a.set_facecolor('#0b5d3b'); a.set_xlim(box[0], box[1]); a.set_ylim(box[2], box[3]); a.set_aspect('equal'); a.set_xticks([]); a.set_yticks([]); seen = set()
    for r in ALL:
        x, y = r[2] * M, r[3] * M; w, h = r[9] * M, r[10] * M
        if round(r[13]) % 180 == 90: w, h = h, w
        if box[0] < x < box[1] and box[2] < y < box[3]:
            a.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc='#d8c27a', ec='none'))
            n = r[1].rsplit('_', 1)[0]
            if n not in seen and (n[0] != 'H' or lab): seen.add(n); q = [(z[2] * M, z[3] * M) for z in ALL if z[1].rsplit('_', 1)[0] == n]; a.text(sum(z[0] for z in q) / len(q), sum(z[1] for z in q) / len(q), n, color='w', fontsize=8, ha='center', va='center')
def wires(a, W, names=True):
    for n, p, q, c in W:
        (x1, y1), (x2, y2) = P[p][:2], P[q][:2]; k = .12 * (1 if c == G else -1)
        a.annotate('', (x2, y2), (x1, y1), arrowprops=dict(arrowstyle='-', color=c, lw=2.2, connectionstyle=f'arc3,rad={k}')); a.plot([x1, x2], [y1, y2], 'o', color=c, ms=5)
        if names: a.text((x1 + x2) / 2 + (y2 - y1) * k / 2, (y1 + y2) / 2 - (x2 - x1) * k / 2, n, color='k', fontsize=7.5, ha='center', va='center', bbox=dict(fc='w', ec=c, pad=1, lw=.8))
f = plt.figure(figsize=(19, 24)); ax = [f.add_axes(r) for r in ((.02, .72, .96, .24), (.02, .46, .96, .24), (.02, .285, .96, .15), (.02, .02, .96, .24))]
base(ax[0], (90, 184, -24, -1), 0); wires(ax[0], A); ax[0].set_title('第 1 步：USB 和稳压（左半，元件面朝自己、USB 口朝上）', fontsize=14)
for s, d in (('J1_A12', -1), ('J1_A1', 1)): x, y = P[s][:2]; ax[0].plot([x, x + d * 1.1], [y, y + .7], color=G, lw=6)
ax[0].text(150, -11.5, 'S1/S2：USB 座最外侧两个地脚，\n各用锡桥接到旁边的外壳固定脚', color='w', fontsize=9, ha='center')
base(ax[1], (176, 292, -34, -1), 0); wires(ax[1], B); ax[1].set_title('第 2 步：主控供电 + ADC 黄线（右半）', fontsize=14)
base(ax[2], (14, 260, -38, -10), 0); wires(ax[2], C); ax[2].set_title('第 3 步：9 片多路开关供电（每片的 7、8 脚相邻，用锡直接桥接）', fontsize=14)
base(ax[3], (10, 156, -104, -24), 1); wires(ax[3], E_); ax[3].set_title('第 4 步：8 颗霍尔 H01~H08 供电', fontsize=14)
f.suptitle('老板子 3c 飞线图    红 = 3.3V   蓝 = 地   黄 = ADC 信号', fontsize=18, y=.985)
plt.savefig(os.path.join(H, '飞线图.png'), dpi=75)
print('线:', [len(v) for v in (A, B, C, E_)], '未知点', [p for W in (A, B, C, E_) for w in W for p in w[1:3] if p not in P])
net = lambda p: P[p][2]
for n, p, q, c in A + B + C + E_:
    ok = net(p) == net(q) == {'#2f7df6': 'GND', '#ef4444': '3V3'}.get(c) or (c == Y and {net(p), net(q)} == {'Z_COM', 'Z_F'})
    if not ok: print('接错!', n, p, net(p), q, net(q))
