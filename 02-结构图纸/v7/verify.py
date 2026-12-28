#!/usr/bin/env python3
"""v7 虚拟验收: 先跑 design.py 验算, 再用 OpenSCAD 检查四层实体干涉与各零件可制造性(网格闭合)。退出码 0 = 通过"""
import collections, os, re, subprocess, sys, tempfile
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__))
O = os.environ.get('OPENSCAD', '/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD')
if subprocess.run([sys.executable, os.path.join(H, 'design.py')]).returncode: sys.exit(1)
T = tempfile.mkdtemp()


def stl(part, *a):
    f = os.path.join(T, re.sub(r'\W', '_', part + ''.join(a)) + '.stl')
    r = subprocess.run([O, '--backend=manifold', '-D', f'part="{part}"', *a, '-o', f, os.path.join(H, 'keycore-v7.scad')], capture_output=True, text=True)
    if not os.path.exists(f):
        if 'empty' in r.stderr: return part, None
        raise SystemExit(f'{part} 渲染失败:\n{r.stderr[-800:]}')
    if re.search(r'WARNING|ERROR', r.stderr): raise SystemExit(f'{part}:\n{r.stderr[-800:]}')
    return part, re.findall(r'vertex (\S+) (\S+) (\S+)', open(f).read())


def volume(v):
    p = [tuple(map(float, q)) for q in v]; s = 0
    for i in range(0, len(p), 3):
        a, b, c = p[i:i + 3]
        s += a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0])
    return abs(s) / 6


hits = ['hit_caps_rest', 'hit_caps_press', 'hit_screen', 'hit_pcb', 'hit_shell', 'hit_ring']
parts = [('plate',), ('shell',), ('ring_lower',), ('ring_upper',), ('jig_frame_1u',), ('jig_frame_space',), ('jig_base',), ('jig_shims',)] + \
        [('cap', '-D', f'wu={w}') for w in (1, 1.25, 1.5, 1.75, 2, 2.25, 2.75, 6.25)]
bad = 0
with ThreadPoolExecutor(4) as ex:
    H1, P1 = list(ex.map(lambda h: stl(h), hits)), list(ex.map(lambda a: stl(*a), parts))
print('\n[6] 四层实体干涉')
for n, v in H1:
    vol = volume(v) if v else 0; ok = vol < 0.01; bad += not ok
    print('  通过  ' if ok else '  失败  ', n, f'重叠 {vol:.3f} mm3')
print('\n[7] 零件')
for a, (n, v) in zip(parts, P1):
    ed = collections.Counter(frozenset((v[i + j], v[i + (j + 1) % 3])) for i in range(0, len(v), 3) for j in range(3))
    ok = all(c % 2 == 0 for c in ed.values()); bad += not ok
    s = [max(float(q[k]) for q in v) - min(float(q[k]) for q in v) for k in range(3)]
    print('  通过  ' if ok else '  失败  ', n, a[-1] if len(a) > 1 else '', '尺寸 %.1f x %.1f x %.1f' % tuple(s), f'体积 {volume(v)/1000:.1f} cm3')
print('\n虚拟验收:', '通过' if not bad else f'未通过 ({bad})')
sys.exit(bool(bad))
