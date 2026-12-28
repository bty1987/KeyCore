"""由 build_pcb.py finish 调用: 写 Gerber(X2 兼容的 RS-274X, mm 4.5) / 钻孔 / 飞针网表 / BOM / 贴片坐标 / 预览图"""
import collections, csv, json, math, os, zipfile
import build_pcb as B
OUT = os.path.join(B.HERE, 'gerber')
NAME, TITLE, TPOS = 'v7', 'KEYCORE-V7', (20, -5)          # 小样板会改这三个
F = {'T': 'Gerber_TopLayer.GTL', 'G': 'Gerber_InnerLayer1.G1', 'P': 'Gerber_InnerLayer2.G2', 'B': 'Gerber_BottomLayer.GBL'}
PARTS = {  # 前缀/位号 -> (品名, 立创编号, 封装, 高度)
    'HALL': ('HAL49ESO', 'C7420984', 'SOT-23-3L'), 'MUX': ('74HC4051D,653', 'C9386', 'SOIC-16'),
    'U1': ('ESP32-S3-WROOM-1-N4R8', 'C2913200', 'SMD-41P'), 'U2': ('AMS1117-3.3', 'C6186', 'SOT-223'),
    'U110': ('USBLC6-2SC6', 'C2687116', 'SOT-23-6'), 'D1': ('SMAJ5.0A', 'C143135', 'SMA'),
    'J1': ('TYPE-C-31-M-12', 'C165948', 'USB-C 16P'), 'LED1': ('E6C0805URAC1UDA-0.80T 红', 'C54770670', '0805'),
    'SW': ('TS-1187A-B-A-B', 'C318884', 'SMD-4P'), '22uF': ('CL21A226MAQNNNE 22uF', 'C45783', '0805'),
    '10uF': ('CL21A106KBYQNNE 10uF', 'C2932476', '0805'), '100nF': ('CL21B104KBCNNNC 100nF', 'C1711', '0805'),
    '10K': ('0805W8F1002T5E 10K', 'C17414', '0805'), '4.7K': ('0805W8F4701T5E 4.7K', 'C17673', '0805'),
    '5.1K': ('0805W8F5101T5E 5.1K', 'C27834', '0805'), '1K': ('0805W8F1001T5E 1K', 'C17513', '0805')}


def part(r):
    if r[0] == 'H': return 'HALL' if len(r) >= 3 else None
    if r in PARTS: return r
    if r.startswith('U10'): return 'MUX'
    if r.startswith('SW'): return 'SW'
    if r in ('J2', 'J3'): return None                              # 排针不贴装
    if r in ('C_V1', 'C_V2'): return '22uF'
    if r in ('C_IN1', 'C_EN', 'C_M1'): return '10uF'
    if r.startswith('C_'): return '100nF'
    if r == 'R_DQ': return '4.7K'
    if r.startswith('R_CC'): return '5.1K'
    if r == 'R_LED': return '1K'
    if r.startswith('R_E'): return '10K'
    raise SystemExit('未归类元件 ' + r)


class G:
    def __init__(s, func):
        s.h = ['G04 KeyCore v7*', '%FSLAX45Y45*%', '%MOMM*%', f'%TF.FileFunction,{func}*%']; s.ap = {}; s.b = []; s.cur = None
    def a(s, k):
        if k not in s.ap: s.ap[k] = 10 + len(s.ap)
        if s.cur != k: s.b.append(f'D{s.ap[k]}*'); s.cur = k
    c = staticmethod(lambda x, y: f'X{round(x * 1e5)}Y{round(y * 1e5)}')
    def flash(s, x, y, shape, w, h=None):
        s.a((shape, round(w, 4), round(h if h is not None else w, 4))); s.b.append(s.c(x, y) + 'D03*')
    def line(s, x1, y1, x2, y2, w):
        s.a(('C', round(w, 4), round(w, 4))); s.b += [s.c(x1, y1) + 'D02*', 'G01' + s.c(x2, y2) + 'D01*']
    def region(s, pts):
        s.b += ['G36*', s.c(*pts[0]) + 'D02*'] + ['G01' + s.c(*p) + 'D01*' for p in pts[1:] + pts[:1]] + ['G37*']
    def pol(s, p): s.b.append(f'%LP{p}*%')
    def save(s, name):
        d = [f'%ADD{n}{k[0]},{k[1]:.4f}' + ('' if k[0] == 'C' else f'X{k[2]:.4f}') + '*%' for k, n in s.ap.items()]
        open(os.path.join(OUT, name), 'w').write('\n'.join(s.h + ['%LPD*%'] + d + ['G01*'] + s.b + ['M02*', '']))


def shape(p): return 'R' if p['shape'] == 'R' else ('C' if abs(p['w'] - p['h']) < 1e-4 else 'O')


def text(g, s, x, y, h, mirror):
    """最小笔画字体: 7 段式数字 + 常用字母"""
    S = dict(zip('0123456789', ['abcdef', 'bc', 'abged', 'abgcd', 'fgbc', 'afgcd', 'afgedc', 'abc', 'abcdefg', 'abcdfg']))
    S.update(A='abcefg', B='cdefg', C='adef', D='bcdeg', E='adefg', F='aefg', H='bcefg', I='ef', J='bcde', K='efghi', L='def', M='abcefj', N='abcef', P='abefg', Q='abcfgk', R='abefgi', S='afgcd', U='bcdef', V='bcdef', W='bcdefm', _='d', Y='bcdfg', X='bcefg', O='abcdef', T='adj', G='acdef', Z='abged')
    S['-'] = 'g'; S['.'] = ''
    w = h * .55
    P = dict(a=(0, 1, 1, 1), b=(1, 1, 1, .5), c=(1, .5, 1, 0), d=(0, 0, 1, 0), e=(0, 0, 0, .5), f=(0, .5, 0, 1), g=(0, .5, 1, .5), h=(0, .5, 1, 1), i=(.3, .5, 1, 0), j=(.5, 1, .5, .5), k=(.5, .3, 1, 0), m=(.5, 0, .5, .5))
    m = -1 if mirror else 1; x0 = x - m * len(s) * h * .8 / 2
    for n, c in enumerate(s):
        for q in S[c]:
            a = P[q]; g.line(x0 + m * (n * h * .8 + a[0] * w), y + a[1] * h, x0 + m * (n * h * .8 + a[2] * w), y + a[3] * h, .13)


def run(b):
    os.makedirs(OUT, exist_ok=True)
    from shapely.geometry import box
    real = [p for p in b['pads'] if not p.get('npth')]
    on = lambda p, l: p['side'] in (l, '*')
    for l, fn, n in (('T', 'Copper,L1,Top', 'Top'), ('B', 'Copper,L4,Bot', 'Bottom')):
        g = G(fn)
        for t in b['tracks']:
            if t['layer'] == l: g.line(t['x1'], t['y1'], t['x2'], t['y2'], t['w'])
        for v in b['vias']: g.flash(v['x'], v['y'], 'C', B.VIA)
        for p in real:
            if on(p, l): g.flash(p['x'], p['y'], shape(p), p['w'], p['h'])
        g.save(F[l])
        m = G(f'Soldermask,{n[:3]}'); ps = G(f'Paste,{n[:3]}')
        for p in b['pads']:
            if p.get('npth'): m.flash(p['x'], p['y'], 'C', p['hole'] + .1)
            elif on(p, l):
                m.flash(p['x'], p['y'], shape(p), p['w'] + .1, p['h'] + .1)
                if p['side'] == l: ps.flash(p['x'], p['y'], shape(p), p['w'], p['h'])
        m.save(f'Gerber_{n}SolderMaskLayer.' + ('GTS' if l == 'T' else 'GBS')); ps.save(f'Gerber_{n}PasteMaskLayer.' + ('GTP' if l == 'T' else 'GBP'))
        s = G(f'Legend,{n[:3]}'); by = collections.defaultdict(list)
        for p in b['pads']: by[p['ref']].append(p)
        pg = [(p['x'] - p['w'] / 2 - .1, p['y'] - p['h'] / 2 - .1, p['x'] + p['w'] / 2 + .1, p['y'] + p['h'] / 2 + .1) for p in b['pads'] if on(p, l)]
        for c in b['comps']:
            if c['side'] != l or part(c['ref']) is None and c['ref'] not in ('J2', 'J3'): continue
            q = by[c['ref']]; x0 = min(p['x'] - p['w'] / 2 for p in q); x1 = max(p['x'] + p['w'] / 2 for p in q); y1 = max(p['y'] + p['h'] / 2 for p in q); y0 = min(p['y'] - p['h'] / 2 for p in q)
            tw = len(c['ref']) * .8 / 2 + .1
            for tx, ty in (((x0 + x1) / 2, y1 + .3), ((x0 + x1) / 2, y0 - 1.3), (x1 + tw + .3, (y0 + y1) / 2 - .5), (x0 - tw - .3, (y0 + y1) / 2 - .5)):
                bb = (tx - tw, ty - .1, tx + tw, ty + 1.1)
                if bb[0] > .5 and bb[2] < B.W - .5 and bb[3] < -.5 and not any(bb[0] < r[2] and r[0] < bb[2] and bb[1] < r[3] and r[1] < bb[3] for r in pg):
                    text(s, c['ref'], tx, ty, 1.0, l == 'B'); pg.append(bb); break
            p1 = next((p for p in q if p['num'] == '1'), None)                 # 1 脚圆点
            if p1 and part(c['ref']) in ('HALL', 'MUX', 'U1', 'U2', 'U110'):
                cx = (x0 + x1) / 2; dx = -1 if p1['x'] < cx else 1
                dot = (p1['x'] + dx * (p1['w'] / 2 + .4), p1['y'])
                if not any(r[0] < dot[0] + .15 and dot[0] - .15 < r[2] and r[1] < dot[1] + .15 and dot[1] - .15 < r[3] for r in pg): s.flash(*dot, 'C', .3)
        text(s, TITLE, *TPOS, 1.5, l == 'B')
        s.save(f'Gerber_{n}SilkscreenLayer.' + ('GTO' if l == 'T' else 'GBO'))
    for net, l in B.PLANE.items():
        g = G(f'Copper,L{2 if l == "G" else 3},Inr')
        g.region([(.3, -.3), (B.W - .3, -.3), (B.W - .3, -B.H + .3), (.3, -B.H + .3)])
        g.pol('C')
        for x, y, d in B.antipads(b, net): g.flash(x, y, 'C', d)
        th = [p for p in real if p['side'] == '*' and p['net'] == net]
        for p in th: g.flash(p['x'], p['y'], 'O' if p['slot'] else 'C', p['w'] + .6, p['h'] + .6)
        g.pol('D')
        for p in th:                                                          # 热焊盘: 四条连筋
            g.flash(p['x'], p['y'], shape(p) if p['shape'] != 'R' else 'R', p['w'], p['h'])
            ex, ey = p['w'] / 2 + .8, p['h'] / 2 + .8
            g.line(p['x'] - ex, p['y'], p['x'] + ex, p['y'], .4); g.line(p['x'], p['y'] - ey, p['x'], p['y'] + ey, .4)
        g.save(F[l])
    o = G('Profile,NP'); c = [(0, 0), (B.W, 0), (B.W, -B.H), (0, -B.H)]
    for i in range(4): o.line(*c[i], *c[(i + 1) % 4], .1)
    o.save('Gerber_BoardOutlineLayer.GKO')

    def drill(name, holes, typ):
        t = sorted({round(h[2], 3) for h in holes})
        L = [f';TYPE={typ}', 'M48', 'METRIC,LZ,0000.00000'] + [f'T{i + 1:02d}C{d:.5f}' for i, d in enumerate(t)] + ['%', 'G05', 'G90']
        for i, d in enumerate(t):
            L.append(f'T{i + 1:02d}')
            for x, y, dd, s in holes:
                if round(dd, 3) == d:
                    e = max(0, s - dd) / 2
                    L.append(f'X{x:.5f}Y{y - e:.5f}G85X{x:.5f}Y{y + e:.5f}' if e else f'X{x:.5f}Y{y:.5f}')
        open(os.path.join(OUT, name), 'w').write('\n'.join(L + ['M30', '']))
    drill('Drill_PTH_Through_Via.DRL', [(v['x'], v['y'], B.VDR, 0) for v in b['vias']], 'PLATED')
    drill('Drill_PTH_Through.DRL', [(p['x'], p['y'], p['hole'], p['slot']) for p in real if p['hole']], 'PLATED')
    drill('Drill_NPTH_Through.DRL', [(p['x'], p['y'], p['hole'], 0) for p in b['pads'] if p.get('npth')], 'NON_PLATED')
    M = 25.4 / 1000
    pf = ['PIN_NO', 'PIN_NAME', 'PIN_X', 'PIN_Y', 'LAYER', 'PIN_TYPE', 'NET_NAME', 'NET_TYPE', 'PAD_SHAPE', 'PAD_SIZEX', 'PAD_SIZEY', 'HOLE_SIZE', 'HOLE_LEN', 'PAD_ANGLE']
    rows = [[i + 1, f"{p['ref']}_{p['num']}", p['x'] / M, p['y'] / M, 'B' if p['side'] == 'B' else 'T', 'SMD' if p['side'] != '*' else 'DIP', p['net'], p['net'] if p['net'] in B.PLANE else '',
             shape(p), p['w'] / M, p['h'] / M, p['hole'] / M, p['slot'] / M, 0] for i, p in enumerate(real)]
    cf = ['COMPONENT_NO', 'COMPONENT_NAME', 'LAYER', 'X_COORDINATE', 'Y_COORDINATE', 'ANGLE']
    json.dump(dict(lengthUnit='mil', remark=['fly_line'], components=dict(fields=cf, rows=[[i + 1, c['ref'], c['side'], c['x'] / M, c['y'] / M, c['angle'] % 360] for i, c in enumerate(b['comps'])]),
                   pins=dict(fields=pf, rows=rows)), open(os.path.join(OUT, 'FlyingProbeTesting.json'), 'w'))
    bom = collections.defaultdict(list)
    for c in b['comps']:
        k = part(c['ref'])
        if k: bom[k].append(c['ref'])
    with open(os.path.join(B.HERE, f'BOM-{NAME}.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f); w.writerow(['Comment', 'Designator', 'Footprint', 'LCSC Part #', 'Quantity', '面'])
        for k, r in bom.items(): w.writerow([PARTS[k][0], ','.join(sorted(r)), PARTS[k][2], PARTS[k][1], len(r), '正面' if k == 'HALL' else '背面'])
    with open(os.path.join(B.HERE, f'CPL-{NAME}.csv'), 'w', encoding='utf-8-sig', newline='') as f:
        w = csv.writer(f); w.writerow(['Designator', 'Mid X', 'Mid Y', 'Layer', 'Rotation'])
        for c in b['comps']:
            if part(c['ref']): w.writerow([c['ref'], f"{c['x']:.3f}mm", f"{c['y']:.3f}mm", 'Top' if c['side'] == 'T' else 'Bottom', c['angle'] % 360])
    with zipfile.ZipFile(os.path.join(B.HERE, f'KeyCore-{NAME}-Gerber.zip'), 'w', zipfile.ZIP_DEFLATED) as z:
        for n in sorted(os.listdir(OUT)):
            if not n.startswith('.'): z.write(os.path.join(OUT, n), n)
    for l in 'TB':
        fl = (lambda x: B.W - x) if l == 'B' else (lambda x: x)
        s = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="-2 -2 {B.W + 4} {B.H + 4}" width="1800"><rect width="{B.W}" height="{B.H}" fill="#0b5d3b"/>']
        for t in b['tracks']:
            if t['layer'] == l: s.append(f'<path d="M{fl(t["x1"]):.3f} {-t["y1"]:.3f}L{fl(t["x2"]):.3f} {-t["y2"]:.3f}" stroke="#3fae75" stroke-width="{t["w"]:.2f}" stroke-linecap="round"/>')
        for v in b['vias']: s.append(f'<circle cx="{fl(v["x"]):.3f}" cy="{-v["y"]:.3f}" r="{.55 if v["net"] in B.PLANE else .3}" fill="{ {"3V3": "#ff4d4f", "GND": "#4da3ff"}.get(v["net"], "#cfa84a")}"/>')
        for p in b['pads']:
            if on(p, l): s.append(f'<rect x="{fl(p["x"]) - p["w"] / 2:.3f}" y="{-p["y"] - p["h"] / 2:.3f}" width="{p["w"]:.3f}" height="{p["h"]:.3f}" fill="{"#111" if p.get("npth") else "#e8c65a"}" rx="{0 if p["shape"] == "R" else min(p["w"], p["h"]) / 2}"/>')
        for c in b['comps']:
            if c['side'] == l: s.append(f'<text x="{fl(c["x"]):.2f}" y="{-c["y"] + .6:.2f}" font-size="1.7" fill="#fff" text-anchor="middle" font-family="Helvetica">{c["ref"]}</text>')
        if B.W > 200: s.append('<g font-size="3.2" font-family="PingFang SC, sans-serif" fill="#fff"><circle cx="150" cy="50" r="1.2" fill="#ff4d4f"/><text x="153" y="51.2">红点 = 通到内部 3V3 电源整层铜的孔</text><circle cx="150" cy="56" r="1.2" fill="#4da3ff"/><text x="153" y="57.2">蓝点 = 通到内部 GND 地整层铜的孔</text><text x="149" y="63.2">电源和地不在表面拉长线，靠这些孔连接</text></g>')
        open(os.path.join(B.HERE, f'预览-{"正面" if l == "T" else "背面"}.svg'), 'w').write('\n'.join(s + ['</svg>']))
    print('已导出:', OUT, f"  元件 {sum(map(len, bom.values()))} 颗 / {len(bom)} 种")
