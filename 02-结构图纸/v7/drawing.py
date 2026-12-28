#!/usr/bin/env python3
"""加工图 PDF（给厂家看的尺寸与公差, 几何以 DXF/STL 为准）。依赖 matplotlib"""
import os, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H)
import design as D
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch, Rectangle, Circle
plt.rcParams['font.sans-serif'] = ['PingFang SC', 'Hiragino Sans GB', 'Arial Unicode MS', 'Heiti TC']; plt.rcParams['axes.unicode_minus'] = False
P = D.P
def dim(ax, a, b, t, off=(0, 0)):
    ax.annotate('', a, b, arrowprops=dict(arrowstyle='<->', lw=.6, color='#b00')); ax.text((a[0] + b[0]) / 2 + off[0], (a[1] + b[1]) / 2 + off[1], t, color='#b00', fontsize=8, ha='center', va='center', backgroundcolor='w')
def page(pdf, title, notes, draw, lim):
    f = plt.figure(figsize=(16.5, 11.7)); ax = f.add_axes([.04, .2, .92, .72]); ax.set_aspect('equal'); ax.axis('off')
    draw(ax); ax.set_xlim(*lim[0]); ax.set_ylim(*lim[1]); f.text(.05, .95, title, fontsize=17, weight='bold')
    f.text(.05, .17, '\n'.join(notes), fontsize=10.5, va='top', linespacing=1.6); pdf.savefig(f); plt.close(f)
def plate(ax):
    ox, oy = D.ox, D.oy
    ax.add_patch(FancyBboxPatch((-ox + 5, -oy + 5), P['plate_w'] - 10, P['plate_d'] - 10, boxstyle='round,pad=0,rounding_size=0', ec='none', fc='none'))
    ax.add_patch(Rectangle((-ox, -oy), P['plate_w'], P['plate_d'], fc='#eef7fb', ec='k', lw=1))
    for k in D.KEYS:
        w, h = D.stem(k['wu']) + .6, P['stem_d'] + .6; ax.add_patch(Rectangle((k['x'] - w / 2, k['y'] - h / 2), w, h, fc='w', ec='k', lw=.7)); ax.text(k['x'], k['y'], k['id'], fontsize=6, ha='center', va='center', color='#888')
    for x, y, _, a in D.RIBS:
        w, h = (P['slot_w'], P['slot_l']) if a == 'x' else (P['slot_l'], P['slot_w']); ax.add_patch(Rectangle((x - w / 2, y - h / 2), w, h, fc='#e33', ec='none'))
    for x, y in D.SCREWS: ax.add_patch(Circle((x - ox, y - oy), 1.6, fc='w', ec='b', lw=.8))
    dim(ax, (-ox, -oy - 7), (P['plate_w'] - ox, -oy - 7), f"{P['plate_w']:.1f} ±0.2"); dim(ax, (-ox - 7, -oy), (-ox - 7, P['plate_d'] - oy), f"{P['plate_d']:.1f}\n±0.2")
    k = D.KEYS[0]; dim(ax, (k['x'], k['y'] + 14), (D.KEYS[1]['x'], k['y'] + 14), '19.05', (0, 4))
def cap(ax):
    for n, w in enumerate((1, 6.25)):
        x0 = n * 60; s = D.stem(w); lw = w * P['pitch'] - P['lip_cut']; top = P['plate_t'] + P['travel']; c = x0 + lw / 2
        ax.add_patch(Rectangle((c - s / 2, 0), s, top, fc='#eef7fb', ec='k')); ax.add_patch(Rectangle((c - lw / 2, top), lw, P['lip_t'], fc='#eef7fb', ec='k'))
        z = D.cap_z(w); d = P['cap_mag_d'] + P['mag_fit']; e = P['cap_mag_t'] + P['cap_mag_inset']
        for q in (-1, 1): ax.add_patch(Rectangle((c + q * s / 2 - (e if q > 0 else 0), z - d / 2), e, d, fc='#e33', alpha=.6))
        dim(ax, (c - s / 2, -2), (c + s / 2, -2), f'{s:.2f}'); dim(ax, (c - lw / 2, top + 3.5), (c + lw / 2, top + 3.5), f'{lw:.2f}'); ax.text(c, 7, f'{w}u', ha='center')
        if n == 0: dim(ax, (-3, 0), (-3, top + P['lip_t']), f"{top + P['lip_t']:.1f}"); dim(ax, (c + s / 2 + 4, 0), (c + s / 2 + 4, z), f'孔心 {z:.2f}', (7, 0))
os.makedirs(os.path.join(H, '加工文件'), exist_ok=True)
with PdfPages(os.path.join(H, '加工文件', '加工图-透明板与键帽.pdf')) as pdf:
    page(pdf, 'KeyCore v7 透明板（1 件，俯视，mm）', [
        f"材料：浇铸亚克力（PMMA），高透；两面铣/选板保证厚度 {P['plate_t']:.1f} ±0.1，四边和孔壁抛光。不要用 PVC。",
        f"黑框：67 个通孔，圆角 R{P['hole_r']}，尺寸公差 +0.1/0。蓝圈：10 个通孔 Ø3.2，不攻丝。外形四角 R5。",
        f"红色：{len(D.RIBS)} 个【底面】盲槽，宽 {P['slot_w']} ×长 {P['slot_l']}（两端半圆），深 {P['rib_z'] + P['rib_mag_d'] / 2 + .05:.2f} ±0.1，槽壁最薄 0.92，请用小刀低速。",
        '几何以 DXF 为准：透明板-通孔-1比1.dxf + 透明板-底面磁铁槽-深4.25.dxf（两图同一原点，均为俯视）。'], plate, ((-25, 315), (-22, 205)))
    rows = '；'.join(f"{w:g}u：下段宽 {D.stem(w):.2f}，帽沿宽 {w * P['pitch'] - P['lip_cut']:.2f}，孔心高 {D.cap_z(w):.2f}，侧孔 {D.pairs(w)}" for w in D.SAG)
    half = rows.split('；')
    page(pdf, 'KeyCore v7 键帽（侧面，mm）', ['材料：透明光敏树脂或 PMMA，实心，公差 ±0.1，下段四侧和顶、底面抛光。',
        f"下段前后 {P['stem_d']}，R{P['stem_r']}；帽沿前后 {P['lip_d']}，厚 {P['lip_t']}。磁铁孔 Ø{P['cap_mag_d'] + P['mag_fit']:.1f} 深 {P['cap_mag_t'] + P['cap_mag_inset']:.1f}。",
        *['；'.join(half[i:i + 2]) for i in (0, 2, 4)], '；'.join(half[6:]) + '（6.25u 前后侧各多一孔）'], cap, ((-8, 182), (-12, 30)))
