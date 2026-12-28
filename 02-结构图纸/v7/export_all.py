#!/usr/bin/env python3
"""导出全部加工文件到 02-结构图纸/v7/加工文件/ (先过 verify.py)。STL 用于打印, DXF 用于 CNC/激光"""
import os, shutil, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
H = os.path.dirname(os.path.abspath(__file__)); OUT = os.path.join(H, '加工文件')
O = os.environ.get('OPENSCAD', '/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD')
if subprocess.run([sys.executable, os.path.join(H, 'verify.py')], stdout=subprocess.DEVNULL).returncode: sys.exit('verify.py 未通过, 不导出')
sys.path.insert(0, H); sys.dont_write_bytecode = True
import collections, design as D
n = collections.Counter(k['wu'] for k in D.KEYS)
jobs = [('透明板-CNC-1件.stl', 'plate', []), ('底壳-1件.stl', 'shell', []), ('下压框-1件.stl', 'ring_lower', []), ('上压框-1件.stl', 'ring_upper', []),
        ('透明板-通孔-1比1.dxf', 'plate_through', []), ('透明板-底面磁铁槽-深4.25.dxf', 'plate_slots', []),
        ('下压框-1比1.dxf', 'ring_lower_2d', []), ('上压框-1比1.dxf', 'ring_upper_2d', [])] + \
       [('底壳-左半.stl', 'shell_left', []), ('底壳-右半.stl', 'shell_right', []), ('底壳-加强板.stl', 'shell_strap', []),
        ('小样-透明板.stl', 'mini_plate', []), ('小样-透明板-通孔.dxf', 'mini_through', []), ('小样-透明板-底面槽-深4.25.dxf', 'mini_slots', []),
        ('小样-上垫框-厚4.stl', 'mini_spacer_up', []), ('小样-下垫框-厚1.6.stl', 'mini_spacer_low', []), ('小样-代屏板-2.5厚.dxf', 'mini_screen', [])] + \
       [(f'键帽-{w:g}u-{c}件.stl', 'cap', ['-D', f'wu={w}']) for w, c in sorted(n.items())]
os.makedirs(OUT, exist_ok=True)
def go(j):
    r = subprocess.run([O, '--backend=manifold', '-D', f'part="{j[1]}"', *j[2], '-o', os.path.join(OUT, j[0]), os.path.join(H, 'keycore-v7.scad')], capture_output=True, text=True)
    return j[0], r.returncode == 0 and 'WARNING' not in r.stderr and 'ERROR' not in r.stderr, r.stderr[-300:]
with ThreadPoolExecutor(4) as ex:
    for name, ok, e in ex.map(go, jobs):
        print('  ' + ('完成' if ok else '失败'), name, '' if ok else e)
        if not ok: sys.exit(1)
