#!/usr/bin/env python3
"""KeyCore v7 PCB 生成器: 5c 网表 + v7 霍尔位 -> 摆位 / 电源孔 / 布线 / DRC / Gerber / BOM / 贴片坐标

依赖: pip install shapely ; FreeRouting 1.9.0 (环境变量 FREEROUTING_JAR) ; Java 17+ (环境变量 JAVA)
用法: build_pcb.py place   生成 work/board.json 和 board.dsn
      build_pcb.py route   调 FreeRouting, 得到 board.ses
      build_pcb.py finish  读 board.ses, DRC, 通过才导出 gerber/ 等生产文件
坐标: 与立创EDA 一致, 原点板左上角, x 向右, y 向上(板内 y 为负), mm。层: T / G(内1 GND) / P(内2 3V3) / B
"""
import collections, csv, json, math, os, re, subprocess, sys, tempfile, zipfile
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.join(HERE, '..', '..')
WORK = os.environ.get('WORK', os.path.join(HERE, 'work'))
W, H = 300.0, 192.0
CLR, TW, VIA, VDR = 0.15, 0.2, 0.6, 0.3
CLASSW = {'VBUS': 0.5, 'USB_DP': 0.25, 'USB_DN': 0.25}
PLANE = {'GND': 'G', '3V3': 'P'}
EPRO = os.path.join(ROOT, '07-PCB/output/final/ProPrj_KeyCore-v43b-5c_2026-10-17.epro2')


def load_5c():
    t = tempfile.mkdtemp()
    with zipfile.ZipFile(EPRO) as z:
        n = [i for i in z.namelist() if i.endswith('.epru')][0]
        open(os.path.join(t, 'b.epru'), 'wb').write(z.read(n))
    env = dict(os.environ, EPRU_PATH=os.path.join(t, 'b.epru'), GEO_OUT=os.path.join(t, 'g.json'), PYTHONDONTWRITEBYTECODE='1')
    subprocess.run([sys.executable, os.path.join(ROOT, '07-PCB/tools/epru_extract.py')], env=env, check=True, stdout=subprocess.DEVNULL)
    return json.load(open(os.path.join(t, 'g.json')))


def place():
    g = load_5c()
    C = {c['ref']: c for c in g['comps']}
    H7 = list(csv.DictReader(open(os.path.join(ROOT, '02-结构图纸/v7/hall-positions-v7.csv'))))
    keyc = collections.defaultdict(list)
    for h in H7: keyc[h['key_no']].append(h)
    centre = {}
    for l in re.findall(r'\[([\d.]+), ([\d.]+), [\d.]+, -?1, [\d.]+, \d\]', open(os.path.join(ROOT, '02-结构图纸/v7/params.scad')).read()):
        centre[str(len(centre) + 1)] = (float(l[0]), float(l[1]) - H)
    old = {r: c for r, c in C.items() if re.fullmatch(r'H\d\d', r)}
    k2ref = {}
    for k, (x, y) in centre.items():
        r = min(old, key=lambda r: math.hypot(old[r]['x'] - x, old[r]['y'] - y))
        assert math.hypot(old[r]['x'] - x, old[r]['y'] - y) < 1.0, (k, r)
        k2ref[k] = r
    assert len(set(k2ref.values())) == 67
    pads, comps, keymap = [], [], []
    tmpl = [p for p in g['pads'] if p['ref'] == 'H01']; t0 = C['H01']
    netof = {(p['ref'], p['num']): p['net'] for p in g['pads']}
    hs = [(k2ref[h['key_no']] + ('B' if h['hall'].endswith('B') else ''), float(h['x_mm']), float(h['eda_y_mm'])) for h in H7]
    muxpin = spread_mux(g, C, hs)
    for h in H7:
        base = k2ref[h['key_no']]; B = h['hall'].endswith('B'); ref = base + ('B' if B else '')
        net = 'HO_K' + ref[1:]
        x, y = float(h['x_mm']), float(h['eda_y_mm'])
        comps.append(dict(ref=ref, x=x, y=y, side='T', angle=180))
        for p in tmpl:
            pads.append(dict(ref=ref, num=p['num'], net=net if p['num'] == '3' else p['net'], x=x + p['x'] - t0['x'], y=y + p['y'] - t0['y'],
                             w=p['h'], h=p['w'], shape='R', side='T', hole=0, slot=0))
        keymap.append((h['key_no'], h['key_wu'], ref, *muxpin[net], h['signal_sign']))
    for p in g['pads']:
        r = p['ref']
        if r in old: continue
        c = C[r]; m = r[0] == 'H'                                    # H1~H6 安装孔不翻面
        turn = p['angle'] % 180 == 90
        assert p['angle'] % 90 == 0
        w, h = (p['h'], p['w']) if turn else (p['w'], p['h'])
        thru = p['hole_t'] is not None
        slot = p['hole_t'] == 'SLOT'
        net = p['net']
        pads.append(dict(ref=r, num=p['num'], net=net, x=p['x'] if m else 2 * c['x'] - p['x'], y=p['y'], w=w, h=h,
                         shape={'RECT': 'R', 'OVAL': 'O', 'ELLIPSE': 'O'}[p['shape']], side='*' if thru else 'B',
                         hole=0.6 if slot else p['hole_d'], slot=p['hole_d'] if slot else 0, npth=thru and not net))
    for r, c in C.items():
        if r not in old: comps.append(dict(ref=r, x=c['x'], y=c['y'], side='B', angle=c['angle']))
    used = collections.Counter((p['ref'], p['num']) for p in pads if p['ref'].startswith('U10') and p['net'].startswith('HO_'))
    assert len(used) == 72 and max(used.values()) == 1
    b = dict(pads=pads, comps=comps, tracks=[], vias=[])
    stitch(b)
    os.makedirs(WORK, exist_ok=True)
    json.dump(b, open(os.path.join(WORK, 'board.json'), 'w'))
    with open(os.path.join(HERE, 'keymap-v7.csv'), 'w') as f:
        f.write('key_no,key_wu,hall_ref,mux,mux_pin,en,channel,signal_sign\n')
        ch = {'13': 0, '14': 1, '15': 2, '12': 3, '1': 4, '5': 5, '2': 6, '4': 7}   # 74HC4051: 引脚 -> Y0..Y7
        for k, wu, ref, u, pin, s in keymap: f.write(f'{k},{wu},{ref},{u},{pin},{int(u[-1])},{ch[pin]},{s}\n')
    dsn(b)
    print(f"元件 {len(comps)}  焊盘 {len(pads)}  电源孔 {len(b['vias'])}  网络 {len({p['net'] for p in pads if p['net']})}")


def spread_mux(g, C, hs):
    """9 片多路开关各放到自己 8 颗霍尔中间, 就近分配通道。返回 {网络: (芯片, 引脚)}, 并原地改 g/C 的坐标与网络"""
    import numpy as np
    from scipy.optimize import linear_sum_assignment as lsa
    X = np.array([h[1:] for h in hs]); cen = np.array([(x, y) for y in (-95, -128, -161) for x in (50, 145, 240)], float)
    for _ in range(40):
        d = ((X[:, None] - np.repeat(cen, 8, 0)[None]) ** 2).sum(2); a = lsa(d)[1] // 8
        cen = np.array([X[a == i].mean(0) for i in range(9)])
    rows = sorted({h[2] for h in hs}); mids = [(p + q) / 2 for p, q in zip(rows, rows[1:])]
    pos = {}
    for i in sorted(range(9), key=lambda i: cen[i][0]):                       # 放在两行键之间, 互不重叠
        c = [(abs(cen[i][0] + dx - cen[i][0]) + abs(m - cen[i][1]), cen[i][0] + dx, m) for m in mids for dx in range(-30, 31, 2)]
        pos[i] = next((x, y) for _, x, y in sorted(c) if 14 < x < W - 14 and all(abs(x - q[0]) > 24 or abs(y - q[1]) > 12 for q in pos.values())
                      and all(math.hypot(max(abs(x - mx) - 10, 0), max(abs(y - my) - 4, 0)) > 4 for mx, my in ((6, -187.5), (150, -187.5), (294, -187.5))))
    P = {p: [(q['x'] - C['U101']['x'], q['y'] - C['U101']['y']) for q in g['pads'] if q['ref'] == 'U101' and q['num'] == p][0] for p in ('13', '14', '15', '12', '1', '5', '2', '4')}
    out = {}
    def move(ref, x, y):
        dx, dy = x - C[ref]['x'], y - C[ref]['y']; C[ref]['x'], C[ref]['y'] = x, y
        for q in g['pads']:
            if q['ref'] == ref: q['x'] += dx; q['y'] += dy
    for n, i in enumerate(sorted(range(9), key=lambda i: (round(pos[i][1]), pos[i][0]), reverse=True)):
        u, (x, y) = f'U{101 + n}', pos[i]
        pins = list(P); idx = [k for k in range(len(hs)) if a[k] == i]
        cost = [[math.hypot(hs[k][1] - (x - P[p][0]), hs[k][2] - (y + 4 * P[p][1])) for p in pins] for k in idx]   # x 取镜像后位置
        for k, p in zip(*lsa(cost)): out['HO_K' + hs[idx[k]][0][1:]] = (u, pins[p])
        inv = {p: net for net, (uu, p) in out.items() if uu == u}
        for q in g['pads']:
            if q['ref'] == u and q['num'] in P: q['net'] = inv[q['num']]
        move(u, x, y); move(f'C_M{n + 3}', x + 8.2, y + 2.0); move(f'R_E{n + 1}', x - 8.2, y)
    return out


def geo(p, grow=0.0):
    from shapely.geometry import box, LineString
    w, h = p['w'], p['h']
    if p['shape'] == 'R': return box(p['x'] - w / 2, p['y'] - h / 2, p['x'] + w / 2, p['y'] + h / 2).buffer(grow, join_style=2 if grow <= 0 else 1)
    r = min(w, h) / 2
    return LineString([(p['x'] - w / 2 + r, p['y'] - h / 2 + r), (p['x'] + w / 2 - r, p['y'] + h / 2 - r + 1e-6)]).buffer(r + grow)


def tgeo(t, grow=0.0):
    from shapely.geometry import LineString
    return LineString([(t['x1'], t['y1']), (t['x2'], t['y2'])]).buffer(t['w'] / 2 + grow)


def stitch(b):
    """每个 GND/3V3 贴片焊盘就近打孔接内层平面 (3c 就败在这里)"""
    from shapely.geometry import Point
    from shapely.strtree import STRtree
    G = [geo(p) for p in b['pads']]; tree = STRtree(G)
    def free(shape, net, side, gap):
        return all(b['pads'][i]['net'] == net or (side and b['pads'][i]['side'] not in ('*', side)) for i in tree.query(shape.buffer(gap)) if G[i].distance(shape) < gap)
    for p in b['pads']:
        if p['net'] not in PLANE or p['side'] == '*': continue
        need = 3 if p['ref'] in ('U2', 'C_V1', 'C_V2') else 1
        got = 0
        for d in [x / 10 for x in range(3, 45)]:
            if got >= need: break
            for k in range(24):
                a = math.radians(k * 15); c, s = math.cos(a), math.sin(a)
                e = min(p['w'] / 2 / abs(c) if abs(c) > 1e-9 else 1e9, p['h'] / 2 / abs(s) if abs(s) > 1e-9 else 1e9)
                x, y = p['x'] + (e + d) * c, p['y'] + (e + d) * s
                if not (0.6 < x < W - 0.6 and -H + 0.6 < y < -0.6): continue
                v = Point(x, y).buffer(VIA / 2)
                if any(b['pads'][i]['side'] != '*' and G[i].distance(v) < 0.1 for i in tree.query(v.buffer(0.1))): continue   # 孔不进贴片焊盘
                if not free(v, p['net'], None, 0.2): continue
                if any(b['pads'][i]['side'] == '*' and G[i].distance(v) < 0.3 for i in tree.query(v.buffer(0.3))): continue   # 离插件孔远一点
                if any(math.hypot(q['x'] - x, q['y'] - y) < (0.9 if q['net'] == p['net'] else 1.0) for q in b['vias']): continue
                t = dict(layer=p['side'], net=p['net'], x1=p['x'], y1=p['y'], x2=x, y2=y, w=min(0.4, p['w'], p['h']))
                tg = tgeo(t)
                if not free(tg, p['net'], p['side'], 0.2): continue
                if any(q['net'] != p['net'] and Point(q['x'], q['y']).buffer(VIA / 2).distance(tg) < 0.2 for q in b['vias']): continue
                if any(q['net'] != p['net'] and (tgeo(q).distance(v) < 0.2 or (q['layer'] == t['layer'] and tgeo(q).distance(tg) < 0.2)) for q in b['tracks']): continue
                b['vias'].append(dict(x=round(x, 4), y=round(y, 4), net=p['net'])); b['tracks'].append(t); got += 1
                break
        assert got, ('电源焊盘打不了孔', p)


def dsn(b):
    u = lambda v: round(v * 1000)
    o = ['(pcb "KeyCore-v7"', '(parser (string_quote ") (space_in_quoted_tokens on) (host_cad "x") (host_version "1"))', '(resolution um 10)', '(unit um)', '(structure',
         '(layer T (type signal) (property (index 0)))', '(layer B (type signal) (property (index 1)))',
         f'(boundary (path pcb 0 0 0 {u(W)} 0 {u(W)} {u(-H)} 0 {u(-H)} 0 0))']
    e = 0.3
    for a in ((0, -H, e, 0), (W - e, -H, W, 0), (0, -e, W, 0), (0, -H, W, -H + e)):
        for l in 'TB': o.append(f'(keepout "" (rect {l} {" ".join(str(u(q)) for q in a)}))')
    for v in b['vias']:
        for l in 'TB': o.append(f'(keepout "" (circle {l} {u(VIA)} {u(v["x"])} {u(v["y"])}))')
    for t in b['tracks']: o.append(f'(keepout "" (path {t["layer"]} {u(t["w"])} {u(t["x1"])} {u(t["y1"])} {u(t["x2"])} {u(t["y2"])}))')
    for p in b['pads']:
        if p.get('npth'):
            for l in 'TB': o.append(f'(keepout "" (circle {l} {u(p["hole"] + 0.2)} {u(p["x"])} {u(p["y"])}))')
    o += ['(via "V")', f'(rule (width {u(TW)}) (clearance {u(CLR + 0.005)}))', ')', '(placement']
    by = collections.defaultdict(list)
    for p in b['pads']:
        if not p.get('npth'): by[p['ref']].append(p)
    for r in by: o.append(f'(component "I{r}" (place "{r}" 0 0 front 0))')
    o += [')', '(library']
    st = {}
    names = {}
    for r, ps in by.items():
        o.append(f'(image "I{r}"')
        for i, p in enumerate(ps):
            k = f"{p['shape']}{u(p['w'])}x{u(p['h'])}{'A' if p['side'] == '*' else p['side']}"; st[k] = p
            n = f'{i + 1}'; names.setdefault(p['net'], []).append(f'"{r}"-"{n}"')
            o.append(f'(pin "{k}" "{n}" {u(p["x"])} {u(p["y"])})')
        o.append(')')
    for k, p in st.items():
        o.append(f'(padstack "{k}"')
        w, h = u(p['w']), u(p['h'])
        for l in ('TB' if p['side'] == '*' else p['side']):
            if p['shape'] == 'R': o.append(f'(shape (rect {l} {-w // 2} {-h // 2} {w // 2} {h // 2}))')
            elif w == h: o.append(f'(shape (circle {l} {w}))')
            else:
                a, dx, dy = min(w, h), max(0, w - h) // 2, max(0, h - w) // 2
                o.append(f'(shape (path {l} {a} {-dx} {-dy} {dx} {dy}))')
        o.append('(attach off))')
    o.append(f'(padstack "V" (shape (circle T {u(VIA)})) (shape (circle B {u(VIA)})) (attach off))')
    o += [')', '(network']
    sig = {n: v for n, v in names.items() if n and n not in PLANE and len(v) > 1}
    for n, v in sig.items(): o.append(f'(net "{n}" (pins {" ".join(v)}))')
    q = lambda ns: ' '.join(f'"{n}"' for n in ns)
    o.append(f'(class "sig" {q(n for n in sig if n not in CLASSW)} (circuit (use_via "V")) (rule (width {u(TW)}) (clearance {u(CLR + 0.005)})))')
    for n, w in CLASSW.items(): o.append(f'(class "c{n}" "{n}" (circuit (use_via "V")) (rule (width {u(w)}) (clearance {u(CLR + 0.005)})))')
    o += [')', '(wiring)', ')']
    open(os.path.join(WORK, 'board.dsn'), 'w').write('\n'.join(o))


def route():
    r = subprocess.run([os.environ.get('JAVA', 'java'), '-jar', os.environ['FREEROUTING_JAR'], '-de', 'board.dsn', '-do', 'board.ses', '-mp', os.environ.get('PASSES', '30')], cwd=WORK)
    sys.exit(r.returncode)


def read_ses(b):
    t = open(os.path.join(WORK, 'board.ses')).read()
    tok = re.findall(r'"[^"]*"|[()]|[^\s()]+', t); pos = 0
    def parse():
        nonlocal pos
        out = []
        while pos < len(tok):
            k = tok[pos]; pos += 1
            if k == '(': out.append(parse())
            elif k == ')': return out
            else: out.append(k.strip('"'))
        return out
    root = parse()[0]
    find = lambda n, k: [c for c in n if isinstance(c, list) and c and c[0] == k]
    rt = find(root, 'routes')[0]; res = find(rt, 'resolution')[0]; f = 1 / (float(res[2]) * 1000)
    for net in find(find(rt, 'network_out')[0], 'net'):
        for w in find(net, 'wire'):
            p = find(w, 'path')[0]; c = [float(v) * f for v in p[3:]]
            for i in range(0, len(c) - 2, 2):
                b['tracks'].append(dict(layer=p[1], net=net[1], w=float(p[2]) * f, x1=c[i], y1=c[i + 1], x2=c[i + 2], y2=c[i + 3]))
        for v in find(net, 'via'): b['vias'].append(dict(x=float(v[2]) * f, y=float(v[3]) * f, net=net[1]))


def heat(b):
    """稳压芯片散热: 输出散热片旁铺一块 3V3 铜并打导热孔到内层。只用空地, 由 drc 复核"""
    from shapely.geometry import Point, LineString, box
    tab = next(p for p in b['pads'] if p['ref'] == 'U2' and p['num'] == '4')
    ob = [geo(p) for p in b['pads'] if p is not tab and p['net'] != '3V3'] + [tgeo(t) for t in b['tracks'] if t['net'] != '3V3'] + [Point(v['x'], v['y']).buffer(VIA / 2) for v in b['vias'] if v['net'] != '3V3']
    smd = [geo(p) for p in b['pads']]; n = m = 0
    for i in range(-14, 15):                                     # 0.5 间距横向铜条, 连成一片
        y = tab['y'] + i * .5; L = R = None
        for x in [tab['x'] + k * .25 for k in range(-40, 41)]:
            if all(o.distance(Point(x, y)) >= .3 + .25 for o in ob):
                L = x if L is None else L; R = x
            elif x < tab['x']: L = R = None
            elif L is not None: break
        if L is None or not L <= tab['x'] <= R: continue
        b['tracks'].append(dict(layer='B', net='3V3', w=.6, x1=L, y1=y, x2=R, y2=y)); n += 1
    for i in range(-4, 5):
        for k in range(-6, 7):
            x, y = tab['x'] + k * 1.4, tab['y'] + i * 1.4; c = Point(x, y).buffer(VIA / 2)
            if any(o.distance(c) < .25 for o in ob) or any(s.distance(c) < .2 for s in smd) or any(math.hypot(v['x'] - x, v['y'] - y) < 1.0 for v in b['vias']): continue
            if not any(t['net'] == '3V3' and t['w'] == .6 and t['x1'] <= x <= t['x2'] and abs(t['y1'] - y) < .3 for t in b['tracks']): continue
            b['vias'].append(dict(x=x, y=y, net='3V3')); m += 1
    print(f'稳压散热: 铜条 {n}, 导热孔 {m}')


def drc(b):
    """间距 / 连通 / 平面完整性, 全部按真实几何"""
    from shapely.geometry import Point, box, LineString
    from shapely.strtree import STRtree
    from shapely.ops import unary_union
    err = []; board = box(0, -H, W, 0); items = []
    for p in b['pads']:
        for l in ('TB' if p['side'] == '*' else p['side']):
            if not p.get('npth'): items.append((l, p['net'] or f"?{p['ref']}.{p['num']}.{p['x']:.2f}", geo(p), f"{p['ref']}.{p['num']}"))
    for t in b['tracks']: items.append((t['layer'], t['net'], tgeo(t), 'track'))
    for v in b['vias']:
        for l in 'TB': items.append((l, v['net'], Point(v['x'], v['y']).buffer(VIA / 2, 32), 'via'))
    mind = 9; par = {}
    def find(a):
        while par.setdefault(a, a) != a: a = par[a]
        return a
    vkey = {}
    for l in 'TB':
        it = [i for i in items if i[0] == l]; gs = [i[2] for i in it]; tr = STRtree(gs)
        for i, a in enumerate(it):
            if not a[2].within(board.buffer(-0.25)) and not a[3].startswith('J1.'): err.append(f'{a[3]} {a[1]} 离板边不足 0.25')
            for j in tr.query(a[2].buffer(CLR)):
                if j <= i: continue
                d = gs[j].distance(a[2])
                if it[j][1] != a[1]:
                    mind = min(mind, d)
                    if d < CLR - 0.002: err.append(f'间距 {d:.3f} 层{l} {a[3]}[{a[1]}] - {it[j][3]}[{it[j][1]}] @ {a[2].centroid.x:.1f},{a[2].centroid.y:.1f}')
                elif d == 0: par[find((l, i))] = find((l, int(j)))
            c = a[2].centroid
            if a[3] == 'via' or any(p['side'] == '*' and a[3] == f"{p['ref']}.{p['num']}" and abs(p['x'] - c.x) < .01 for p in b['pads'] if p['side'] == '*'):
                k = (a[1], round(c.x, 2), round(c.y, 2))
                if k in vkey: par[find((l, i))] = find(vkey[k])
                vkey[k] = (l, i)
        for i, a in enumerate(it): a[2]; items[items.index(a)] = (*a, (l, i))
    # 孔到孔 / 孔到铜
    hs = [Point(v['x'], v['y']).buffer(VDR / 2) for v in b['vias']]
    for p in b['pads']:
        if p['hole']:
            e = max(0, p['slot'] - p['hole']) / 2
            hs.append(LineString([(p['x'], p['y'] - e), (p['x'], p['y'] + e + 1e-6)]).buffer(p['hole'] / 2))
    pt = STRtree(hs)
    for i, h in enumerate(hs):
        for j in pt.query(h.buffer(0.25)):
            if j > i and hs[j].distance(h) < 0.25: err.append(f'孔到孔 {hs[j].distance(h):.2f} @ {h.centroid.x:.1f},{h.centroid.y:.1f}')
    cu = STRtree([i[2] for i in items])
    for p in b['pads']:
        if p.get('npth'):
            c = Point(p['x'], p['y']).buffer(p['hole'] / 2)
            for j in cu.query(c.buffer(0.2)):
                if items[j][2].distance(c) < 0.2 - .002: err.append(f"NPTH {p['ref']} 离铜不足 0.2")
    # 平面
    for net, layer in PLANE.items():
        cut = unary_union([Point(x, y).buffer(d / 2) for x, y, d in antipads(b, net)])
        pl = box(0.3, -H + 0.3, W - 0.3, -0.3).difference(cut)
        parts = list(pl.geoms) if pl.geom_type == 'MultiPolygon' else [pl]
        big = max(parts, key=lambda q: q.area)
        for v in b['vias']:
            if v['net'] == net and not big.contains(Point(v['x'], v['y'])): err.append(f'{net} 过孔不在平面主块 {v}')
        if big.area < 0.9 * W * H: err.append(f'{net} 平面过碎')
        root = None
        for it in items:
            if it[1] == net and (it[3] == 'via' or it[3].split('.')[0] in ('J1', 'J2', 'J3')):
                if root is None: root = it[4]
                else: par[find(it[4])] = find(root)
    comp = collections.defaultdict(set)
    for it in items:
        if it[3] not in ('track', 'via') and it[1][0] != '?': comp[it[1]].add(find(it[4]))
    for n, c in comp.items():
        if len(c) > 1: err.append(f'开路 {n}: {len(c)} 块')
    err += mech(b)
    print(f"走线 {len(b['tracks'])}  过孔 {len(b['vias'])}  网络 {len(comp)}  最小异网间距 {mind:.3f}")
    return err


def mech(b):
    """与外壳/压框的配合: 尺寸取自 02-结构图纸/v7/design.py"""
    sys.path.insert(0, os.path.join(ROOT, '02-结构图纸/v7')); import design as D
    err = []; by = collections.defaultdict(list)
    for p in b['pads']: by[p['ref']].append(p)
    holes = [(p['x'], p['y'] + H) for p in b['pads'] if re.fullmatch(r'H\d', p['ref'])]
    for m in D.MOUNTS:
        if min(math.hypot(m[0] - x, m[1] - y) for x, y in holes) > 0.1: err.append(f'支撑柱 {m} 与 PCB 安装孔对不上')
    for r, ps in by.items():
        if re.fullmatch(r'H\d', r): continue
        side = 'T' if re.match(r'H\d\d', r) else 'B'
        x0, x1 = min(p['x'] - p['w'] / 2 for p in ps), max(p['x'] + p['w'] / 2 for p in ps)
        y0, y1 = min(p['y'] - p['h'] / 2 for p in ps) + H, max(p['y'] + p['h'] / 2 for p in ps) + H
        if side == 'B':
            for mx, my in D.MOUNTS:
                d = math.hypot(max(x0 - mx, 0, mx - x1), max(y0 - my, 0, my - y1))
                if d < 3.5 + 0.3: err.append(f'{r} 离支撑柱中心 {d:.1f}, 需 ≥3.8')
        elif min(x0, y0, W - x1, D.P['screen_d'] - y1) < D.P['ring_w'] + 0.3: err.append(f'{r} 碰压框')
    j = next(c for c in b['comps'] if c['ref'] == 'J1')
    if abs(j['x'] - 150.2) > 0.2: err.append('USB 口与外壳开口不对中')
    return err


def antipads(b, net):
    out = [(v['x'], v['y'], VIA + 0.4) for v in b['vias'] if v['net'] != net]
    for p in b['pads']:
        if p['hole']: 
            if p['net'] != net:
                for dy in ((-1, 0, 1) if p['slot'] else (0,)): out.append((p['x'], p['y'] + dy * (p['slot'] - p['hole']) / 2, max(p['hole'], p['w']) + 0.5))
    return out


def finish():
    b = json.load(open(os.path.join(WORK, 'board.json'))); read_ses(b)
    if any(p['ref'] == 'U2' for p in b['pads']): heat(b)
    err = drc(b)
    for e in err[:40]: print('  ✗', e)
    print('DRC:', '通过' if not err else f'{len(err)} 项不通过')
    json.dump(b, open(os.path.join(WORK, 'routed.json'), 'w'))
    if err: sys.exit(1)
    import export; export.run(b)


if __name__ == '__main__': {'place': place, 'route': route, 'finish': finish}[sys.argv[1]]()
