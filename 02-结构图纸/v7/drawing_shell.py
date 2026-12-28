#!/usr/bin/env python3
"""外壳、压框、层叠的尺寸图 PDF。依赖 matplotlib"""
import os, sys
sys.dont_write_bytecode = True
from matplotlib.patches import Rectangle, Circle
import drawing as G
D, P, dim = G.D, G.P, G.dim
ox, oy, w = D.ox, D.oy, P['wall']
zt = -P['gap_screen']; zb = zt - P['screen_t']; pt = zb - P['gap_pcb']; pb = pt - P['pcb_t']; zi = pb - P['bay_h']; zo = zi - P['base_t']; top = P['plate_t'] + P['travel'] + P['lip_t']
def shell(ax):
    ax.add_patch(Rectangle((-ox, -oy), P['plate_w'], P['plate_d'], fc='#ddd', ec='k')); ax.add_patch(Rectangle((w - ox, w - oy), P['plate_w'] - 2 * w, P['plate_d'] - 2 * w, fc='w', ec='k'))
    for y in (50, 95, 140): ax.add_patch(Rectangle((60, y), 180, 4, fc='#bcd', ec='k', lw=.6))
    for y in (112, 122, 132, 152, 162, 172): ax.add_patch(Rectangle((28.35, y - 1.65), 79.3, 3.3, fc='#bfe3c4', ec='k', lw=.5))
    for x, y, a, c in ((210, 193, 75, 4), (210, -5, 75, 4), (-5, 110, 4, 70), (301, 110, 4, 70)): ax.add_patch(Rectangle((x, y), a, c, fc='#f7c8ea', ec='k', lw=.6))
    for x, y in D.SCREWS: ax.add_patch(Circle((x - ox, y - oy), 1.25, fc='w', ec='b'))
    for i, (x, y) in enumerate(D.MOUNTS): ax.add_patch(Circle((x, y), 3.5, fc='#ddd', ec='k')); ax.add_patch(Circle((x, y), 1.2, fc='#e33', ec='none')); ax.text(x, y - 7, f'({x:g}, {y:g})', fontsize=7, ha='center')
    ax.add_patch(Rectangle((142.2, P['pcb_d'] + 1), 16, w - 1 + 0, fc='#fe9', ec='k')); ax.text(150, P['pcb_d'] + 13, 'USB-C 口 16×10', ha='center', fontsize=8)
    ax.add_patch(Rectangle((40, P['pcb_d'] + 1), 70, w - 1, fc='#fe9', ec='k')); ax.text(75, P['pcb_d'] + 13, 'HDMI / 屏供电口 70×8', ha='center', fontsize=8)
    ax.plot([128, 128], [-oy - 3, P['plate_d'] - oy + 3], 'm--', lw=1); ax.text(128, -oy - 6, '分两半打印的切线 x=128', color='m', fontsize=8, ha='center')
    dim(ax, (-ox, -oy - 12), (P['plate_w'] - ox, -oy - 12), f"{P['plate_w']:.0f}"); dim(ax, (-ox - 6, -oy), (-ox - 6, P['plate_d'] - oy), f"{P['plate_d']:.0f}"); dim(ax, (w - ox, 25), (P['plate_w'] - w - ox, 25), f"内腔 {P['plate_w'] - 2 * w:.0f}"); dim(ax, (225, w - oy), (225, P['plate_d'] - w - oy), f"内腔 {P['plate_d'] - 2 * w:.0f}")
def stack(ax):
    k = 4.0
    def r(x, z0, ww, z1, c, t='', **q): ax.add_patch(Rectangle((x, z0 * k), ww, (z1 - z0) * k, fc=c, ec='k', lw=.8)); ax.text(x + ww / 2, (z0 + z1) / 2 * k, t, ha='center', va='center', fontsize=q.get('fs', 9))
    r(0, zo, 24, 0, '#ddd', '壳壁\n8'); r(24, zo, 170, zi, '#ddd', f"底 {P['base_t']:g}"); r(40, zi, 14, pb, '#ddd', '支撑柱'); r(28, pb, 160, pt, '#3a7', f"PCB {P['pcb_t']}")
    r(28, pt, 9, zb, '#fc6', '', fs=6); r(28, zb, 160, zt, '#333'); ax.text(110, (zb + zt) / 2 * k, f"屏 {P['screen_t']}", color='w', ha='center', va='center', fontsize=9); r(28, zt, 9, -P['foam'], '#fc6'); r(28, -P['foam'], 9, 0, '#999')
    r(0, 0, 60, P['plate_t'], '#cfeaf5', f"透明板 {P['plate_t']:g}")
    for x in (62, 121):
        r(x, 0, 48, P['plate_t'] + P['travel'], '#eef7fb'); r(x - 4, P['plate_t'] + P['travel'], 56, top, '#eef7fb'); z = D.cap_z(1)
        for q in (x + 1.5, x + 37.5): r(q, z - 2, 9, z + 2, '#e55', '磁', fs=7)
        ax.text(x + 24, 28, '键帽', ha='center', fontsize=10); r(x + 19, pt, 9, pt + P['hall_h'], '#000')
    r(112, 0, 7, P['plate_t'], '#cfeaf5'); r(114, 1.2, 3, 4.2, '#e55'); r(171, 0, 23, P['plate_t'], '#cfeaf5')
    r(120, pb - 3.2, 34, pb, '#8a8', '主控 3.2', fs=8); r(70, zi + .6, 40, zi + 9, '#99b', 'HDMI 驱动板 ≤11', fs=8)
    for i, (a, b, t) in enumerate(((zo, 0, f'壳高 {-zo:.1f}'), (zt, 0, f"气隙 {P['gap_screen']:g}"), (pt, zb, f"间隙 {P['gap_pcb']}"), (zi, pb, f"元件仓 {P['bay_h']:g}"), (P['plate_t'], P['plate_t'] + P['travel'], f"行程 {P['travel']}"), (zo, top, f'总高 {top - zo:.1f}'))): dim(ax, (200 + i * 9, a * k), (200 + i * 9, b * k), t)
    ax.text(5, 62, '黑色小块 = 霍尔；橙色 = 压框；灰色薄层 = 泡棉 1.0；红色 = 磁铁', fontsize=9)
with G.PdfPages(os.path.join(G.H, '加工文件', '加工图-外壳与层叠.pdf')) as pdf:
    G.page(pdf, 'KeyCore v7 底壳（俯视，mm）', ['材料：首件打印 PLA/PETG 试装；正式件可用铝 CNC 或尼龙打印。壁厚 8，底厚 3，外角 R5。几何以 STL 为准。',
        '蓝圈：10 个 M3 自攻底孔 Ø2.5，从顶面深 14。圆柱：6 根支撑柱 Ø7 高 12，顶上红点为 Ø2.4 定位销，高出 1.9。',
        '蓝灰条：3 条散热缝 180×4。绿条：6 条驱动板安装槽 3.3 宽，适配任意孔距。粉色：4 段排线通道，内壁加深 4，顶部留 1.5。原点为 PCB 前左角。', '打印机放不下时打印左右两半：4 根 Ø3×20 销钉 + 环氧粘接，内底居中贴加强板 34×192×2（会挡住一小段散热缝，正常）。'], shell, ((-25, 315), (-28, 212)))
    G.page(pdf, 'KeyCore v7 层叠图（高度按比例放大，宽度示意，mm）', [f"最坏情况：按到底离屏 ≥0.8，霍尔离屏背 ≥0.2。装配前必须量：屏厚、驱动板高度、透明板厚度。"], stack, ((-5, 258), (zo * k_ - 5 if (k_ := 4.0) else 0, 72)))
