#!/usr/bin/env python3
"""KeyCore v7 唯一设计源：四层共用一套参数 -> 生成 params.scad / hall-positions-v7.csv，并做虚拟验算。

用法: python3 02-结构图纸/v7/design.py      退出码 0 = 全部通过
坐标: PCB 前左角为原点, x 向右, y 向后, 单位 mm;  z 以厚板底面 = 0
磁场/磁力为理想模型(均匀磁化圆柱), 只用于选型; 手感与信号以实测为准
"""
import math, os, re, sys

HERE = os.path.dirname(os.path.abspath(__file__))
P = dict(
    pitch=19.05,
    # 键帽
    stem_cut=3.65, stem_d=15.4, stem_r=1.2, lip_cut=1.05, lip_d=18.0, lip_t=1.5,
    cap_mag_d=4.0, cap_mag_t=3.0, cap_mag_inset=0.5, mag_fit=0.1,
    # 厚板
    plate_w=318.0, plate_d=210.0, plate_t=9.0, hole_gap=0.3, hole_r=1.5,
    rib_mag_d=3.0, rib_mag_t=1.0, rib_z=2.7, slot_w=1.2, slot_l=4.2,
    # 层叠
    travel=2.8, gap_screen=4.0, screen_w=300.2, screen_d=187.4, screen_t=2.5,
    active_w=293.7, active_d=165.2, active_front=3.3, gap_pcb=1.6, hall_h=1.1,
    pcb_w=300.0, pcb_d=192.0, pcb_t=1.6,
    # 外壳
    wall=8.0, base_t=3.0, bay_h=12.0, foam=0.5, ring_w=3.0,
)
BR = 1.43           # N52 剩磁 T
RHO = 1.18e-3       # 键帽密度 g/mm3
HALL_MV_PER_MT = (9.0, 14.0)   # 3.3V 下灵敏度估计区间, 待实测
HALL_DEPTH = 0.3    # 感应点在霍尔顶面以下
HALL_IN = 3.0       # 偏置霍尔: 在侧磁内侧的距离
FREE_CH = ['U102.2', 'U102.4', 'U104.2', 'U104.4', 'U106.2']   # 5c 多路开关空脚


def disc(R, n=5):
    out = []
    for i in range(n):
        r = (i + .5) * R / n; m = max(6, round(2 * math.pi * r / (R / n)))
        out += [(r * math.cos(2 * math.pi * k / m), r * math.sin(2 * math.pi * k / m), 2 * math.pi * r * R / n / m) for k in range(m)]
    return out


def magnet(x, y, z, s, d, t, axis='x'):
    """s=+1: N 朝 +axis"""
    return [((x + g * t / 2, y + a, z + b) if axis == 'x' else (x + a, y + g * t / 2, z + b)) + (g * s * BR * w,)
            for g in (1, -1) for a, b, w in disc(d / 2)]


def bz(charges, p):
    t = 0
    for x, y, z, q in charges:
        dx, dy, dz = p[0] - x, p[1] - y, p[2] - z
        t += q * dz / (dx * dx + dy * dy + dz * dz) ** 1.5
    return t / (4 * math.pi) * 1e3


def fz(A, B):
    """B 对 A 的 z 向力, gf"""
    t = 0
    for ax, ay, az, aq in A:
        for bx, by, bz_, bq in B:
            dx, dy, dz = ax - bx, ay - by, az - bz_
            t += aq * bq * dz / (dx * dx + dy * dy + dz * dz) ** 1.5
    return t / (4 * math.pi * 4e-7 * math.pi) * 1e-6 / 9.81e-3


def load_keys():
    t = open(os.path.join(HERE, '..', 'thickplate-v4.scad'), encoding='utf-8').read()
    t = re.search(r'frame_holes = (\[.*?\]\]);', t, re.S)[1]
    k = [tuple(map(float, m)) for m in re.findall(r'\[([\d.]+), ([\d.]+), ([\d.]+)\]', t)]
    rows = {}
    for x, y, w in k: rows.setdefault(y, []).append((x, w))
    out, n = [], 0
    for y in sorted(rows, reverse=True):
        for i, (x, w) in enumerate(sorted(rows[y])):
            n += 1
            out.append(dict(id=n, x=x, y=y, wu=w, pol=1 if i % 2 == 0 else -1))   # pol=1: N 朝外
    return out


KEYS = load_keys()
stem = lambda w: w * P['pitch'] - P['stem_cut']
mag_x = lambda w: stem(w) / 2 - P['cap_mag_inset'] - P['cap_mag_t'] / 2
mass = lambda w: (stem(w) * P['stem_d'] * (P['plate_t'] + P['travel']) + (w * P['pitch'] - P['lip_cut']) * P['lip_d'] * P['lip_t']) * RHO

# 单侧一对磁铁的回弹力曲线 (键帽磁铁比墙磁低 p)
_c = mag_x(1)
CURVE = [(p / 10, fz(magnet(_c, 0, -p / 10, 1, P['cap_mag_d'], P['cap_mag_t']),
                     magnet(P['pitch'] / 2, 0, 0, 1, P['rib_mag_d'], P['rib_mag_t']))) for p in range(0, 42)]


def force(p):
    i = min(int(p * 10), len(CURVE) - 2); f = p * 10 - i
    return CURVE[i][1] * (1 - f) + CURVE[i + 1][1] * f


def pairs(w): return 4 if w >= 6 else 2          # 空格前后各加一颗


def sag(w):
    n, m = pairs(w), mass(w)
    return next(p for p in (k / 100 for k in range(200)) if n * force(p) >= m)


SAG = {w: round(sag(w), 2) for w in sorted({k['wu'] for k in KEYS})}
cap_z = lambda w: P['rib_z'] - SAG[w]            # 磁铁孔高度按自重下沉补偿, 使帽底静止时与板底齐平


def cap_charges(k, press=0.0):
    z, s, w = cap_z(k['wu']) - press, k['pol'], k['wu']
    c = magnet(k['x'] + mag_x(w), k['y'], z, s, P['cap_mag_d'], P['cap_mag_t']) + \
        magnet(k['x'] - mag_x(w), k['y'], z, -s, P['cap_mag_d'], P['cap_mag_t'])
    if pairs(w) == 4:
        yy = P['stem_d'] / 2 - P['cap_mag_inset'] - P['cap_mag_t'] / 2
        c += magnet(k['x'], k['y'] + yy, z, s, P['cap_mag_d'], P['cap_mag_t'], 'y') + \
             magnet(k['x'], k['y'] - yy, z, -s, P['cap_mag_d'], P['cap_mag_t'], 'y')
    return c


def halls():
    out, extra = [], 0
    for k in KEYS:
        o = mag_x(k['wu']) - HALL_IN
        if k['wu'] == 1: xs = [('', 0)]
        elif k['wu'] < 2: xs = [('', -o)]
        else: xs = [('', -o), ('B', o)]
        for suf, dx in xs:
            ch = ''
            if suf: ch = FREE_CH[extra]; extra += 1
            out.append(dict(name=f"H{k['id']:02d}{suf}", key=k, x=k['x'] + dx, y=k['y'], ch=ch))
    return out


HALLS = halls()
HZ = -(P['gap_screen'] + P['screen_t'] + P['gap_pcb'] - P['hall_h'] + HALL_DEPTH)


def ribs():
    """墙磁: (x, y, 方向, 轴) ; 方向使它与两侧键帽都相吸"""
    out, rows = [], {}
    for k in KEYS: rows.setdefault(k['y'], []).append(k)
    for y, r in rows.items():
        out.append((r[0]['x'] - r[0]['wu'] * P['pitch'] / 2, y, -r[0]['pol'], 'x'))
        for k in r: out.append((k['x'] + k['wu'] * P['pitch'] / 2, y, k['pol'], 'x'))
        for k in r:
            if pairs(k['wu']) == 4:
                out += [(k['x'], y + P['pitch'] / 2, k['pol'], 'y'), (k['x'], y - P['pitch'] / 2, -k['pol'], 'y')]
    return out


RIBS = ribs()
SCREWS = [(4, 4), (4, 105), (4, 206), (314, 4), (314, 105), (314, 206), (110, 4), (208, 4), (110, 206), (208, 206)]
MOUNTS = [(6.05, 4.45), (150.05, 4.45), (294.05, 4.45), (6.2, 184.8), (294.2, 184.8), (150.2, 154.8)]   # 取自 3c 钻孔/元件坐标
ox, oy = (P['plate_w'] - P['pcb_w']) / 2, (P['plate_d'] - P['pcb_d']) / 2

FAIL = []
def check(name, ok, detail):
    print(('  通过  ' if ok else '  失败  ') + name + ': ' + detail)
    if not ok: FAIL.append(name)


def rect_gap(a, b):
    dx, dy = max(a[0] - b[2], b[0] - a[2]), max(a[1] - b[3], b[1] - a[3])
    return math.hypot(max(dx, 0), max(dy, 0)) if max(dx, dy) > 0 else max(dx, dy)


def run():
    hole = lambda k: (k['x'] - stem(k['wu']) / 2 - P['hole_gap'], k['y'] - P['stem_d'] / 2 - P['hole_gap'],
                      k['x'] + stem(k['wu']) / 2 + P['hole_gap'], k['y'] + P['stem_d'] / 2 + P['hole_gap'])
    lip = lambda k: (k['x'] - (k['wu'] * P['pitch'] - P['lip_cut']) / 2, k['y'] - P['lip_d'] / 2,
                     k['x'] + (k['wu'] * P['pitch'] - P['lip_cut']) / 2, k['y'] + P['lip_d'] / 2)
    print('\n[1] 数量与排布')
    check('键数', len(KEYS) == 67, str(len(KEYS)))
    check('霍尔数 = 多路开关通道', len(HALLS) == 72, f'{len(HALLS)} / 72')
    n_cap = sum(pairs(k['wu']) for k in KEYS)
    print(f'        磁铁: 键帽 {n_cap} 颗, 墙磁 {len(RIBS)} 颗')
    K = range(len(KEYS))
    g = min(rect_gap(hole(KEYS[i]), hole(KEYS[j])) for i in K for j in K if i < j)
    check('键孔间隔墙', g >= 3.0, f'最薄 {g:.2f}')
    g = min(rect_gap(lip(KEYS[i]), lip(KEYS[j])) for i in K for j in K if i < j)
    check('帽沿互不相碰', g >= 0.8, f'最小 {g:.2f}')
    print('\n[2] 厚板')
    def slot(r):
        a, b = P['slot_w'] / 2, P['slot_l'] / 2
        if r[3] == 'y': a, b = b, a
        return (r[0] - a, r[1] - b, r[0] + a, r[1] + b)
    g = min(rect_gap(slot(r), hole(k)) for r in RIBS for k in KEYS)
    check('磁铁槽到键孔壁厚', g >= 0.85, f'最薄 {g:.2f}')
    g = min(rect_gap(slot(a), slot(b)) for i, a in enumerate(RIBS) for b in RIBS[:i])
    check('磁铁槽互不相交', g >= 1.0, f'最近 {g:.2f}')
    top = P['plate_t'] - (P['rib_z'] + P['rib_mag_d'] / 2 + 0.05)
    check('槽顶剩余厚度', top >= 3, f'{top:.2f}')
    g = min(rect_gap((sx - ox - 1.7, sy - oy - 1.7, sx - ox + 1.7, sy - oy + 1.7), hole(k)) for sx, sy in SCREWS for k in KEYS)
    check('螺丝孔到键孔', g >= 3, f'{g:.2f}')
    print('\n[3] 层叠最坏情况 (板厚与帽长 ±0.1, 屏间隙 ±0.2)')
    c = (P['gap_screen'] - .2) - (P['travel'] + .2)
    check('按到底离屏', c >= 0.5, f'{c:.2f}')
    c = P['gap_pcb'] - 0.2 - P['hall_h'] - 0.1
    check('霍尔离屏背', c >= 0.2, f'{c:.2f}')
    m = (P['screen_w'] - P['active_w']) / 2
    check('压框不挡显示区', P['ring_w'] <= m and P['ring_w'] <= P['active_front'], f"压框 {P['ring_w']} / 边框 {m:.2f}, {P['active_front']}")
    a = ((P['pcb_w'] - P['active_w']) / 2, P['active_front'], (P['pcb_w'] + P['active_w']) / 2, P['active_front'] + P['active_d'])
    out = [k['id'] for k in KEYS if not (a[0] <= hole(k)[0] and a[1] <= hole(k)[1] and hole(k)[2] <= a[2] and hole(k)[3] <= a[3])]
    check('全部键孔在显示区内', not out, '是' if not out else f'超出 {out}')
    g = min(math.hypot(h['x'] - x, h['y'] - y) for h in HALLS for x, y in MOUNTS)
    check('霍尔到 PCB 安装孔', g >= 6, f'{g:.1f}')
    print('\n[4] 回弹 (估算)')
    for w in SAG:
        n, mm = pairs(w), mass(w); f = [n * force(SAG[w] + d) - mm for d in (0.5, 1, 1.5, 2, 2.5, P['travel'])]
        check(f'{w}u', max(f) >= 30 and max(f) <= 110 and f[-1] >= 15,
              f'重 {mm:.1f}g 下沉补偿 {SAG[w]:.2f}  净力 0.5/1/2/到底 = {f[0]:.0f}/{f[1]:.0f}/{f[3]:.0f}/{f[5]:.0f} gf')
    check('磁铁孔不破底', min(cap_z(w) for w in SAG) >= (P['cap_mag_d'] + P['mag_fit']) / 2, f'最低孔心 {min(cap_z(w) for w in SAG):.2f}')
    print('\n[5] 霍尔信号 (估算, 按到底 %.1fmm)' % P['travel'])
    own, worst = {}, (0, '')
    for h in HALLS:
        p = (h['x'], h['y'], HZ)
        s = abs(bz(cap_charges(h['key'], P['travel']), p) - bz(cap_charges(h['key']), p))
        own.setdefault(h['key']['wu'], []).append(s)
        x = sum(abs(bz(cap_charges(k, P['travel']), p) - bz(cap_charges(k), p)) for k in KEYS
                if k is not h['key'] and rect_gap(lip(k), lip(h['key'])) < 3)
        worst = max(worst, (x / s, f"{h['name']} 周围键全按下 {x:.2f}mT / 自身 {s:.2f}mT"))
    for w, s in sorted(own.items()):
        check(f'{w}u 信号', min(s) >= 5.5, f'{min(s):.1f} mT, 约 {min(s)*HALL_MV_PER_MT[0]:.0f}~{min(s)*HALL_MV_PER_MT[1]:.0f} mV')
    check('串扰(最坏)', worst[0] <= 0.25, f'{worst[0]*100:.0f}%  {worst[1]}')
    mono = []
    for w in own:
        h = next(h for h in HALLS if h['key']['wu'] == w); p = (h['x'], h['y'], HZ)
        v = [bz(cap_charges(h['key'], d * P['travel'] / 12), p) * h['key']['pol'] for d in range(13)]
        mono.append(all(b > a for a, b in zip(v, v[1:])) or all(b < a for a, b in zip(v, v[1:])))
    check('行程曲线单调', all(mono), '全部键宽')


def emit():
    f = open(os.path.join(HERE, 'params.scad'), 'w', encoding='utf-8')
    f.write('// 由 design.py 生成, 勿手改\n')
    for k, v in P.items(): f.write(f'{k} = {v};\n')
    f.write(f'pcb_ox = {ox}; pcb_oy = {oy};\n')
    f.write('// [x, y, 键宽u, 极性(1=N朝外), 磁铁孔高, 磁铁对数x2]\nkeys = [' + ', '.join(f"[{k['x']}, {k['y']}, {k['wu']}, {k['pol']}, {cap_z(k['wu']):.2f}, {pairs(k['wu'])}]" for k in KEYS) + '];\n')
    f.write('// [键宽u, 磁铁孔高, 侧磁数]\ncap_types = [' + ', '.join(f'[{w}, {cap_z(w):.2f}, {pairs(w)}]' for w in SAG) + '];\n')
    f.write('// [x, y, 是否前后向]\nribs = [' + ', '.join(f"[{x:.3f}, {y:.3f}, {int(a == 'y')}]" for x, y, _, a in RIBS) + '];\n')
    f.write('halls = [' + ', '.join(f"[{h['x']:.3f}, {h['y']:.3f}]" for h in HALLS) + '];\n')
    f.write('screws = ' + str([list(s) for s in SCREWS]) + ';\nmounts = ' + str([list(s) for s in MOUNTS]) + ';\n')
    f.close()
    with open(os.path.join(HERE, 'hall-positions-v7.csv'), 'w', encoding='utf-8') as f:
        f.write('hall,key_no,key_wu,x_mm,eda_y_mm,signal_sign,new_mux_pin\n')
        for h in HALLS:
            f.write(f"{h['name']},{h['key']['id']},{h['key']['wu']},{h['x']:.3f},{h['y'] - P['pcb_d']:.3f},{h['key']['pol']:+d},{h['ch']}\n")


if __name__ == '__main__':
    run(); emit()
    print('\n结论:', '全部通过' if not FAIL else '未通过 -> ' + ', '.join(FAIL))
    sys.exit(bool(FAIL))
