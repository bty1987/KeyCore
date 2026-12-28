#!/usr/bin/env python3
"""虚拟万用表: 用第三方库 gerbonara 解析下单文件, 画成 0.05mm 像素, 再从 USB 口量到每颗霍尔。
与 gerber_check.py 的解析和算法完全独立。依赖: pip install gerbonara numpy scipy pillow
用法: meter_sim.py <Gerber 目录>    退出码 0 = 供电和地全通"""
import json, os, re, sys, warnings
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage
warnings.filterwarnings('ignore')
from gerbonara import GerberFile, ExcellonFile
from gerbonara.utils import MM
from gerbonara import graphic_primitives as gp
D = sys.argv[1]; R = 20; W, H = 304 * R, 196 * R
px = lambda x, y: ((x + 2) * R, (2 - y) * R)
def draw(d, o):
    f = 1 if o.polarity_dark else 0
    if isinstance(o, gp.Circle): x, y = px(o.x, o.y); r = o.r * R; d.ellipse([x - r, y - r, x + r, y + r], fill=f)
    elif isinstance(o, gp.Line):
        a, b = px(o.x1, o.y1), px(o.x2, o.y2); w = o.width * R; d.line([a, b], fill=f, width=max(1, round(w)))
        for x, y in (a, b): d.ellipse([x - w / 2, y - w / 2, x + w / 2, y + w / 2], fill=f)
    elif isinstance(o, gp.Arc): 
        a = o.to_arc_poly() if hasattr(o, 'to_arc_poly') else None
        if a: draw(d, a)
    elif isinstance(o, gp.Rectangle): draw(d, o.to_arc_poly())
    elif isinstance(o, gp.ArcPoly):
        pts = [px(*p) for p in o.approximate_arcs(max_error=.02).outline]
        if len(pts) > 2: d.polygon(pts, fill=f)
    else: raise SystemExit(f'未支持图形 {type(o)}')
lab, off = [], 0; imgs = []
for f in ('Gerber_TopLayer.GTL', 'Gerber_InnerLayer1.G1', 'Gerber_InnerLayer2.G2', 'Gerber_BottomLayer.GBL'):
    im = Image.new('1', (W, H)); d = ImageDraw.Draw(im)
    for ob in GerberFile.open(os.path.join(D, f)).objects:
        for p in ob.to_primitives(MM): draw(d, p)
    l, n = ndimage.label(np.array(im)); l[l > 0] += off; off += n; lab.append(l)
par = list(range(off + 1))
def find(a):
    while par[a] != a: par[a] = par[par[a]]; a = par[a]
    return a
nh = 0
for f in ('Drill_PTH_Through.DRL', 'Drill_PTH_Through_Via.DRL'):
    q = os.path.join(D, f)
    if not os.path.exists(q): continue
    for ob in ExcellonFile.open(q).objects:
        for p in ob.to_primitives(MM):
            nh += 1; x0, y0, x1, y1 = (p.x - p.r, p.y - p.r, p.x + p.r, p.y + p.r) if isinstance(p, gp.Circle) else (min(p.x1, p.x2) - p.width / 2, min(p.y1, p.y2) - p.width / 2, max(p.x1, p.x2) + p.width / 2, max(p.y1, p.y2) + p.width / 2)
            a, b = px(x0, y1), px(x1, y0); s = np.s_[int(a[1]):int(b[1]) + 1, int(a[0]):int(b[0]) + 1]
            ids = [i for l in lab for i in np.unique(l[s]) if i]
            for i in ids[1:]: par[find(int(i))] = find(int(ids[0]))
rows = json.load(open(os.path.join(D, 'FlyingProbeTesting.json')))['pins']['rows']; M = .0254; P = {}
for r in rows:
    x, y = px(r[2] * M, r[3] * M); P.setdefault(r[1], (find(int(lab[3 if r[4] == 'B' else 0][int(y), int(x)])), r[6]))
def group(net): return {k: v[0] for k, v in P.items() if v[1] == net}
ok = lambda a, b: P[a][0] == P[b][0] and P[a][0] != 0
usbv = next(k for k in P if k.startswith('J1_') and P[k][1] == 'VBUS'); usbg = next(k for k in P if re.match(r'J1_[AB]\d', k) and P[k][1] == 'GND')
h1 = sorted(k for k in P if re.match(r'H\d\dB?_1$', k)); h2 = [k[:-1] + '2' for k in h1]; h3 = [k[:-1] + '3' for k in h1]
mux = [k for k in P if re.match(r'U10\d_16$', k)]
print(f'第三方解析: 孔 {nh}, 引脚 {len(P)}')
R_ = [('USB 5V → 稳压芯片输入 U2.3', [(usbv, 'U2_3')]), ('USB 地 → 稳压芯片地 U2.1', [(usbg, 'U2_1')]), ('稳压输出 U2.2 → 霍尔电源脚', [('U2_2', k) for k in h1]), ('USB 地 → 霍尔地脚', [(usbg, k) for k in h2]),
      ('稳压输出 → 主控供电 U1.2', [('U2_2', 'U1_2')]), ('USB 地 → 主控地 U1.1', [(usbg, 'U1_1')]), ('稳压输出 → 9 片多路开关供电', [('U2_2', k) for k in mux]),
      ('多路开关汇总 U101.3 → 主控 ADC U1.4', [('U101_3', 'U1_4')])]
R_.append(('霍尔信号脚 → 多路开关', [(k, next((m for m in P if m.startswith('U10') and P[m][1] == P[k][1]), k)) for k in h3]))
bad = 0
for t, ps in R_:
    n = sum(ok(a, b) and a != b for a, b in ps); bad += n < len(ps); print(('  通  ' if n == len(ps) else '  断  ') + f'{t}: {n}/{len(ps)} 通')
s = P['U2_2'][0] == P[usbg][0] or P[usbv][0] == P[usbg][0] or P[usbv][0] == P['U2_2'][0]; bad += s
print('  短路  电源/地相碰' if s else '  通过  5V、3.3V、地 三者互不相碰'); print('结论:', '不通过' if bad else '供电、地、信号全通'); sys.exit(bool(bad))
