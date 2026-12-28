#!/usr/bin/env python3
"""由板子数据画原理图 PDF(网络标号式), 不是手画, 与 Gerber 同源。用法: schematic.py <board.json> <keymap.csv> <输出.pdf>  依赖 matplotlib"""
import collections, csv, json, re, sys
import matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import Rectangle
plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Hiragino Sans GB', 'Arial Unicode MS']
b = json.load(open(sys.argv[1])); km = list(csv.DictReader(open(sys.argv[2])))
N = collections.defaultdict(dict)
for p in b['pads']:
    if p['num'] and not p.get('npth'): N[p['ref']][p['num']] = p['net'] or '空'
COL = {'GND': '#2563eb', '3V3': '#dc2626', 'VBUS': '#ea580c', '空': '#aaa'}
def chip(ax, x, y, ref, title, L, R, w=16, names={}):
    n = max(len(L), len(R)); h = n * 2.2 + 1.5
    ax.add_patch(Rectangle((x, y - h), w, h, fc='#fffbe6', ec='k')); ax.text(x + w / 2, y + .6, f'{ref}  {title}', ha='center', fontsize=9, weight='bold')
    for S, side in ((L, -1), (R, 1)):
        for i, q in enumerate(S):
            yy = y - 1.6 - i * 2.2; e = x if side < 0 else x + w; net = N[ref].get(q, '?'); c = COL.get(net, '#15803d')
            ax.plot([e, e + side * 3], [yy, yy], color=c, lw=1.2); ax.text(e + side * 3.4, yy, net, color=c, fontsize=7.5, ha='right' if side < 0 else 'left', va='center')
            ax.text(e - side * .5, yy, f'{q} {names.get(q, "")}'.strip(), fontsize=6.5, ha='left' if side < 0 else 'right', va='center')
def page(pdf, t, W=170, H=115):
    f = plt.figure(figsize=(16.5, 11.7)); ax = f.add_axes([.02, .02, .96, .92]); ax.set_xlim(0, W); ax.set_ylim(0, H); ax.axis('off'); f.suptitle(t, fontsize=15, y=.975); return f, ax
two = lambda r: (r, *[N[r][k] for k in ('1', '2')])
VAL = dict(C_V='22uF', C_IN1='10uF', C_IN2='100nF', C_EN='10uF', C_M1='10uF', C_M='100nF', R_CC='5.1K', R_DQ='4.7K', R_LED='1K', R_E='10K')
val = lambda r: next((VAL[k] for k in sorted(VAL, key=len, reverse=True) if r == k or (k in ('C_V', 'R_CC', 'R_E') and r.startswith(k)) or (k == 'C_M' and r.startswith('C_M') and r != 'C_M1')), '')
with PdfPages(sys.argv[3]) as pdf:
    f, ax = page(pdf, 'KeyCore v7 原理图 1/3：电源、USB、主控（同名标号 = 相连）')
    chip(ax, 22, 108, 'J1', 'USB-C 座', ['A4', 'B9', 'A9', 'B4', 'A1', 'A12', 'B1', 'B12', 'S1'], ['A5', 'B5', 'A6', 'B6', 'A7', 'B7', 'A8', 'B8'])
    chip(ax, 72, 108, 'U110', 'USB 防静电', ['1', '2', '3'], ['6', '5', '4']); chip(ax, 72, 93, 'D1', '5V 防浪涌', ['1'], ['2'])
    chip(ax, 72, 82, 'U2', '稳压 AMS1117-3.3', ['3', '1'], ['2', '4'], names={'3': '输入', '1': '地', '2': '输出', '4': '输出'})
    chip(ax, 72, 68, 'SW1', 'BOOT 键', ['1', '2'], ['3', '4']); chip(ax, 72, 55, 'SW2', '复位键', ['1', '2'], ['3', '4'])
    chip(ax, 72, 42, 'J2', '温度探头(不装)', ['1', '2', '3'], []); chip(ax, 72, 28, 'J3', '调试串口(不装)', ['1', '2', '3', '4'], [])
    u = [str(i) for i in range(1, 42)]; chip(ax, 125, 108, 'U1', 'ESP32-S3-WROOM-1-N4R8', u[:21], u[21:], 20)
    ax.text(3, 80, '电阻、电容、指示灯', fontsize=10, weight='bold')
    rc = [r for r in N if re.match(r'(C_|R_|LED)', r)]
    for i, r in enumerate(sorted(rc)):
        _, p, q = two(r); ax.text(3, 77 - i * 2.45, f'{r:<7} {val(r):<6}  {p}  —  {q}', fontsize=7.6)
    pdf.savefig(f); plt.close(f)
    f, ax = page(pdf, 'KeyCore v7 原理图 2/3：9 片多路开关 74HC4051')
    nm = {'13': 'Y0', '14': 'Y1', '15': 'Y2', '12': 'Y3', '1': 'Y4', '5': 'Y5', '2': 'Y6', '4': 'Y7', '3': '公共', '6': '使能', '11': 'A', '10': 'B', '9': 'C', '16': 'VCC', '7': 'VEE', '8': 'GND'}
    for i in range(9): chip(ax, 16 + (i % 3) * 56, 110 - (i // 3) * 37, f'U{101 + i}', '74HC4051', ['13', '14', '15', '12', '1', '5', '2', '4'], ['3', '6', '11', '10', '9', '16', '7', '8'], names=nm)
    pdf.savefig(f); plt.close(f)
    f, ax = page(pdf, 'KeyCore v7 原理图 3/3：72 颗霍尔（1 脚=3V3，2 脚=GND，3 脚=下表信号）')
    for i, k in enumerate(km):
        c, r = divmod(i, 24); h = k['hall_ref']; assert (N[h]['1'], N[h]['2']) == ('3V3', 'GND') and N[h]['3'] == N[k['mux']][k['mux_pin']]
        ax.text(6 + c * 56, 106 - r * 4.3, f"{h:<5} 键{k['key_no']:>2} ({float(k['key_wu']):g}u)   {N[h]['3']}  →  {k['mux']} 的 {k['mux_pin']} 脚", fontsize=9.5)
    pdf.savefig(f); plt.close(f)
print('原理图:', sys.argv[3])
