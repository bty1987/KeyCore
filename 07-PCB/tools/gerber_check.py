#!/usr/bin/env python3
"""下单前检查：只用最终导出的 Gerber + 钻孔 + 飞针网表，独立重建铜皮连接，查开路与短路。

用法: python3 07-PCB/tools/gerber_check.py <Gerber 目录>
退出码: 0 通过 / 1 有问题 / 2 输入无法解析

适用于立创EDA 专业版导出的 4 层板。不检查间距、线宽、丝印，也不判断网表本身是否画对；
单引脚网络会列出，需要人工确认是否本该接到别处。
"""
import json, math, os, re, sys
from collections import defaultdict

LAYERS = ['Gerber_TopLayer.GTL', 'Gerber_InnerLayer1.G1', 'Gerber_InnerLayer2.G2', 'Gerber_BottomLayer.GBL']
DRILLS = ['Drill_PTH_Through.DRL', 'Drill_PTH_Through_Via.DRL']
MIL = 0.0254
EPS = 0.002


def die(msg):
    print('无法检查:', msg)
    sys.exit(2)


def parse_layer(path):
    """返回 strokes[(x1,y1,x2,y2,r)], flashes[(x,y,hw,hh,是否矩形)], regions[Region]"""
    ap, cur, x, y, op, mode = {}, None, 0.0, 0.0, 2, 1
    strokes, flashes, regions, region = [], [], [], None
    text = open(path, encoding='utf-8', errors='replace').read()
    if '%MOMM*%' not in text or '%FSLAX45Y45*%' not in text:
        die(f'{path} 的单位或坐标格式不是预期的 MM / 4.5')
    clear = False                      # %LPC*% 之后的闪绘是从已有铺铜区里挖掉的
    for l in text.split('\n'):
        l = l.strip()
        m = re.match(r'%ADD(\d+)([A-Za-z]\w*),([\d.X]+)\*%', l)
        if m:
            v = [float(k) for k in m[3].split('X')]
            if m[2] not in ('C', 'R', 'O'):
                die(f'{path} 使用了不支持的光圈 {m[2]}')
            ap[int(m[1])] = (v[0] / 2, (v[1] if m[2] != 'C' and len(v) > 1 else v[0]) / 2, m[2] == 'R')
            continue
        if l in ('%LPC*%', '%LPD*%'):
            clear = l == '%LPC*%'; continue
        if not l or l[0] == '%' or l.startswith('G04'):
            continue
        if l.startswith('G36'):
            region = []; continue
        if l.startswith('G37'):
            regions.append(Region(region)); region = None; continue
        m = re.match(r'(?:G54)?D(\d+)\*$', l)
        if m and int(m[1]) >= 10:
            cur = int(m[1]); continue
        g = re.match(r'G0?([123])(?!\d)', l)
        if g:
            mode = int(g[1])
        mx, my = re.search(r'X(-?\d+)', l), re.search(r'Y(-?\d+)', l)
        if not (mx or my):
            continue
        nx = int(mx[1]) / 1e5 if mx else x
        ny = int(my[1]) / 1e5 if my else y
        d = re.search(r'D0?([123])\*', l)
        if d:
            op = int(d[1])
        pts = [(nx, ny)]
        if op == 1 and mode in (2, 3):
            i, j = re.search(r'I(-?\d+)', l), re.search(r'J(-?\d+)', l)
            cx, cy = x + (int(i[1]) / 1e5 if i else 0), y + (int(j[1]) / 1e5 if j else 0)
            r, a0, a1 = math.hypot(x - cx, y - cy), math.atan2(y - cy, x - cx), math.atan2(ny - cy, nx - cx)
            if mode == 3 and a1 <= a0 + 1e-9: a1 += 2 * math.pi
            if mode == 2 and a1 >= a0 - 1e-9: a1 -= 2 * math.pi
            pts = [(cx + r * math.cos(a0 + (a1 - a0) * k / 24), cy + r * math.sin(a0 + (a1 - a0) * k / 24))
                   for k in range(1, 24)] + pts
        if clear and op != 2:
            if op != 3 or region is not None: die(f'{path} 反极性里只支持闪绘')
            for q in regions: q.cut.append((nx, ny, *ap[cur]))
        elif region is not None:
            if op == 2: region.append([])
            region[-1].extend(pts)
        elif op == 1:
            for px, py in pts:
                strokes.append((x, y, px, py, ap[cur][0])); x, y = px, py
        elif op == 3:
            flashes.append((nx, ny, *ap[cur]))
        x, y = nx, ny
    return strokes, flashes, regions


class Region:
    """铺铜区；边按 y 分桶，奇偶规则判断点是否在铜内"""
    def __init__(self, contours):
        self.b, self.cut = defaultdict(list), []
        for poly in contours:
            for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
                if y1 != y2:
                    for k in range(math.floor(min(y1, y2)), math.floor(max(y1, y2)) + 1):
                        self.b[k].append((x1, y1, x2, y2))

    def has(self, px, py):
        if any(abs(px - f[0]) < f[2] and abs(py - f[1]) < f[3] and (f[4] or d_seg_pad((px, py, px, py), f) <= 0) for f in self.cut): return False
        c = False
        for x1, y1, x2, y2 in self.b.get(math.floor(py), ()):
            if (y1 > py) != (y2 > py) and px < (x2 - x1) * (py - y1) / (y2 - y1) + x1:
                c = not c
        return c


def d_pt_seg(px, py, s):
    x1, y1, x2, y2 = s[:4]
    L = (x2 - x1) ** 2 + (y2 - y1) ** 2
    t = 0 if L == 0 else max(0, min(1, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / L))
    return math.hypot(px - x1 - t * (x2 - x1), py - y1 - t * (y2 - y1))


def d_seg_seg(a, b):
    o = lambda ax, ay, bx, by, cx, cy: (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    if (o(*a[:4], *b[:2]) * o(*a[:4], *b[2:4]) < 0) and (o(*b[:4], *a[:2]) * o(*b[:4], *a[2:4]) < 0):
        return 0.0
    return min(d_pt_seg(a[0], a[1], b), d_pt_seg(a[2], a[3], b), d_pt_seg(b[0], b[1], a), d_pt_seg(b[2], b[3], a))


def d_seg_pad(s, f):
    """线段中心线到焊盘铜边的距离"""
    x, y, hw, hh, rect = f
    if not rect:
        r = min(hw, hh)
        return d_seg_seg(s, (x - hw + r, y - hh + r, x + hw - r, y + hh - r)) - r
    if any(abs(ex - x) <= hw and abs(ey - y) <= hh for ex, ey in (s[:2], s[2:4])): return 0.0
    c = [(x - hw, y - hh), (x + hw, y - hh), (x + hw, y + hh), (x - hw, y + hh)]
    return min(d_seg_seg(s, (*c[k], *c[(k + 1) % 4])) for k in range(4))


def pads_touch(a, b):
    if a[4] and b[4]:
        return abs(a[0] - b[0]) < a[2] + b[2] - EPS and abs(a[1] - b[1]) < a[3] + b[3] - EPS
    if a[4]: a, b = b, a
    r = min(a[2], a[3])
    return d_seg_pad((a[0] - a[2] + r, a[1] - a[3] + r, a[0] + a[2] - r, a[1] + a[3] - r), b) < r - EPS


def box(o, r): return min(o[0], o[2]) - r, min(o[1], o[3]) - r, max(o[0], o[2]) + r, max(o[1], o[3]) + r


def pairs(A, B=None):
    """包围盒相交的候选对（5mm 网格）"""
    grid, same = defaultdict(list), B is None
    B = A if same else B
    cells = lambda b: ((i, j) for i in range(int(b[0] // 5), int(b[2] // 5) + 1) for j in range(int(b[1] // 5), int(b[3] // 5) + 1))
    for j, b in enumerate(B):
        for c in cells(b): grid[c].append(j)
    for i, a in enumerate(A):
        for j in {j for c in cells(a) for j in grid.get(c, ())}:
            b = B[j]
            if (not same or j < i) and a[0] <= b[2] and b[0] <= a[2] and a[1] <= b[3] and b[1] <= a[3]: yield i, j


def main():
    if len(sys.argv) != 2: die('请给出一个 Gerber 目录')
    G = sys.argv[1]
    for f in LAYERS + DRILLS[:1] + ['FlyingProbeTesting.json']:
        if not os.path.exists(os.path.join(G, f)): die(f'缺少 {f}')
    layers = [parse_layer(os.path.join(G, f)) for f in LAYERS]
    holes = set()
    for f in DRILLS:
        p = os.path.join(G, f)
        if os.path.exists(p):
            t = open(p).read()
            if 'METRIC' not in t: die(f'{f} 不是公制')
            tool, dia = None, {}
            for l in t.split('\n'):
                m = re.match(r'T(\d+)C([\d.]+)', l)
                if m: dia[m[1]] = float(m[2]); continue
                m = re.match(r'T(\d+)$', l.strip())
                if m: tool = m[1]; continue
                c = [(float(a), float(b)) for a, b in re.findall(r'X(-?\d+\.?\d*)Y(-?\d+\.?\d*)', l)]
                if c: holes.add((*c[0], *c[-1], dia.get(tool, 0.3) / 2))   # 槽孔取两端
    pins = json.load(open(os.path.join(G, 'FlyingProbeTesting.json'), encoding='utf-8'))['pins']
    pins = [dict(zip(pins['fields'], r)) for r in pins['rows']]

    parent = {}
    def find(a):
        parent.setdefault(a, a)
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def join(a, b): parent[find(a)] = find(b)

    holes = sorted(holes)
    hb = [box(h, h[4]) for h in holes]
    for li, (st, fl, rg) in enumerate(layers):
        sb = [box(s, s[4]) for s in st]
        fb = [(f[0] - f[2], f[1] - f[3], f[0] + f[2], f[1] + f[3]) for f in fl]
        for i, j in pairs(sb):
            if d_seg_seg(st[i], st[j]) < st[i][4] + st[j][4] - EPS: join(('s', li, i), ('s', li, j))
        for i, j in pairs(sb, fb):
            if d_seg_pad(st[i], fl[j]) < st[i][4] - EPS: join(('s', li, i), ('f', li, j))
        for i, j in pairs(fb):
            if pads_touch(fl[i], fl[j]): join(('f', li, i), ('f', li, j))
        for h, i in pairs(hb, sb):
            if d_seg_seg(st[i], holes[h]) < st[i][4] + holes[h][4] - EPS: join(('h', h), ('s', li, i))
        for h, i in pairs(hb, fb):
            if d_seg_pad(holes[h], fl[i]) < holes[h][4] - EPS: join(('h', h), ('f', li, i))
        for k, r in enumerate(rg):
            for i, s in enumerate(st):
                if r.has(s[0], s[1]) or r.has(s[2], s[3]): join(('s', li, i), ('r', li, k))
            for i, f in enumerate(fl):
                if any(r.has(f[0] + dx * f[2], f[1] + dy * f[3]) for dx, dy in ((0, 0), (1, 0), (-1, 0), (0, 1), (0, -1))):
                    join(('f', li, i), ('r', li, k))
            for h, o in enumerate(holes):
                if r.has(o[0], o[1]) or r.has(o[2], o[3]): join(('h', h), ('r', li, k))

    nets, owners, lost = defaultdict(lambda: defaultdict(set)), defaultdict(set), []
    for p in pins:
        n = p['NET_NAME']
        if not n: continue
        x, y = p['PIN_X'] * MIL, p['PIN_Y'] * MIL
        sides = [3] if p['LAYER'] == 'B' else [0]
        hit = [('f', li, i) for li in sides for i, f in enumerate(layers[li][1]) if abs(f[0] - x) < 0.06 and abs(f[1] - y) < 0.06]
        if not hit: lost.append(p['PIN_NAME']); continue
        root = find(hit[0]); nets[n][root].add(p['PIN_NAME']); owners[root].add(n)
    if lost: print(f'警告: {len(lost)} 个引脚在 Gerber 上找不到焊盘，未检查:', ', '.join(lost[:10]))

    opens = {n: sorted(g.values(), key=len, reverse=True) for n, g in nets.items() if len(g) > 1}
    shorts = [sorted(o) for o in owners.values() if len(o) > 1]
    single = [f'{n}({next(iter(next(iter(g.values()))))})' for n, g in nets.items()
              if not re.fullmatch(r'NET_\d+', n) and sum(map(len, g.values())) == 1]
    print(f'孔 {len(holes)}  网络 {len(nets)}  引脚 {len(pins)}')
    print(f'\n开路网络: {len(opens)}')
    for n, g in sorted(opens.items(), key=lambda k: -len(k[1])):
        print(f'  {n}: 断成 {len(g)} 块；脱离主块的引脚如 {", ".join(sorted(p for s in g[1:] for p in s)[:6])}')
    print(f'\n短路: {len(shorts)}')
    for s in shorts: print('  ', ' + '.join(s[:12]), '...' if len(s) > 12 else '')
    print(f'\n单引脚网络（人工确认是否漏接）: {len(single)}')
    for s in single: print('  ', s)
    bad = bool(opens or shorts or lost)
    print('\n结论:', '不通过' if bad else ('开短路通过，请确认上面的单引脚网络' if single else '通过'))
    sys.exit(bad)


if __name__ == '__main__':
    main()
