#!/usr/bin/env python3
"""给 CNC 厂家的 STEP 文件。与 OpenSCAD 模型各自独立建模, 再与已导出的 STL 比体积。依赖: pip install cadquery ; 先跑 export_all.py"""
import os, re, sys
sys.dont_write_bytecode = True
H = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, H); OUT = os.path.join(H, '加工文件')
import cadquery as cq, design as D
P = D.P; ox, oy = D.ox, D.oy
def vol(f):
    v = [tuple(map(float, q)) for q in re.findall(r'vertex (\S+) (\S+) (\S+)', open(os.path.join(OUT, f)).read())]
    return abs(sum(a[0] * (b[1] * c[2] - b[2] * c[1]) - a[1] * (b[0] * c[2] - b[2] * c[0]) + a[2] * (b[0] * c[1] - b[1] * c[0]) for a, b, c in zip(v[::3], v[1::3], v[2::3]))) / 6
def rr(w, d, r, h, z=0): return cq.Workplane('XY', origin=(0, 0, z)).rect(w, d).extrude(h).edges('|Z').fillet(r)
bad = 0
def save(s, name, stl):
    global bad
    cq.exporters.export(s, os.path.join(OUT, name)); a, b = s.val().Volume() if len(s.vals()) == 1 else sum(x.Volume() for x in s.vals()), vol(stl); e = abs(a - b) / b; ok = e < .003 and all(x.isValid() for x in s.vals()); bad += not ok
    print(('  一致  ' if ok else '  不符  ') + f'{name}  {a / 1000:.2f} / {b / 1000:.2f} cm3  差 {e * 100:.2f}%')
def plate():
    s = rr(P['plate_w'], P['plate_d'], 5, P['plate_t']).translate((P['pcb_w'] / 2, P['pcb_d'] / 2, 0))
    for w in {k['wu'] for k in D.KEYS}:
        c = cq.Workplane('XY', origin=(0, 0, -1)).pushPoints([(k['x'], k['y']) for k in D.KEYS if k['wu'] == w]).rect(D.stem(w) + 2 * P['hole_gap'], P['stem_d'] + 2 * P['hole_gap']).extrude(P['plate_t'] + 2).edges('|Z').fillet(P['hole_r']); s = s.cut(c)
    for ax, ang in (('x', 90), ('y', 0)):
        s = s.cut(cq.Workplane('XY', origin=(0, 0, -1)).pushPoints([(r[0], r[1]) for r in D.RIBS if r[3] == ax]).slot2D(P['slot_l'], P['slot_w'], ang).extrude(1 + P['rib_z'] + P['rib_mag_d'] / 2 + .05))
    return s.cut(cq.Workplane('XY', origin=(0, 0, -1)).pushPoints([(x - ox, y - oy) for x, y in D.SCREWS]).circle(1.6).extrude(P['plate_t'] + 2))
def cap(w):
    sw = D.stem(w); dp = P['cap_mag_t'] + P['cap_mag_inset']; r = (P['cap_mag_d'] + P['mag_fit']) / 2; z = D.cap_z(w)
    s = rr(sw, P['stem_d'], P['stem_r'], P['plate_t'] + P['travel']).union(rr(w * P['pitch'] - P['lip_cut'], P['lip_d'], 2, P['lip_t'], P['plate_t'] + P['travel']))
    for g in (-1, 1):
        s = s.cut(cq.Workplane('YZ', origin=(g * (sw / 2 - dp), 0, z)).circle(r).extrude(g * (dp + 1)))
        if D.pairs(w) == 4: s = s.cut(cq.Workplane('XZ', origin=(0, g * (P['stem_d'] / 2 - dp), z)).circle(r).extrude(-g * (dp + 1)))
    return s
def shell():
    pb = -(P['gap_screen'] + P['screen_t'] + P['gap_pcb'] + P['pcb_t']); zi = pb - P['bay_h']; zo = zi - P['base_t']; W = P['wall']; cx, cy = P['pcb_w'] / 2, P['pcb_d'] / 2
    bx = lambda x, y, z, a, b, c: cq.Workplane('XY').box(a, b, c, centered=False).translate((x, y, z))
    s = rr(P['plate_w'], P['plate_d'], 5, -zo, zo).translate((cx, cy, 0)).cut(bx(W - ox, W - oy, zi, P['plate_w'] - 2 * W, P['plate_d'] - 2 * W, 100))
    s = s.union(cq.Workplane('XY', origin=(0, 0, zi - .5)).pushPoints(D.MOUNTS).circle(3.5).extrude(P['bay_h'] + .5)).union(cq.Workplane('XY', origin=(0, 0, zi - .5)).pushPoints(D.MOUNTS).circle(1.2).extrude(P['bay_h'] + P['pcb_t'] + .8))
    s = s.cut(cq.Workplane('XY', origin=(0, 0, -14)).pushPoints([(x - ox, y - oy) for x, y in D.SCREWS]).circle(1.25).extrude(15))
    for b in [(142.2, P['pcb_d'], pb - 6.65, 16, 20, 10), (40, P['pcb_d'], zi + 1, 70, 20, 8)] + [(60, y, zo - 1, 180, 4, P['base_t'] + 2) for y in (50, 95, 140)] + [(x, y, zi, a, c, -zi - 1.5) for x, y, a, c in ((210, 192.9, 75, 4.1), (210, -5, 75, 4.1), (-5, 110, 4.1, 70), (300.9, 110, 4.1, 70))]: s = s.cut(bx(*b))
    return s.cut(cq.Workplane('XY', origin=(0, 0, zo - 1)).pushPoints([(68, y) for y in (112, 122, 132, 152, 162, 172)]).slot2D(79.3, 3.3).extrude(P['base_t'] + 2))
save(plate(), '透明板-CNC-1件.step', '透明板-CNC-1件.stl'); save(shell(), '底壳-1件.step', '底壳-1件.stl')
import collections
for w, c in sorted(collections.Counter(k['wu'] for k in D.KEYS).items()): save(cap(w), f'键帽-{w:g}u-{c}件.step', f'键帽-{w:g}u-{c}件.stl')
sys.exit(bool(bad))
