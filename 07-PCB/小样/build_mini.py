#!/usr/bin/env python3
"""第 2 关小样板: 1 片 74HC4051 + 8 颗霍尔(6 个 1u + 1 个 2u 双霍尔), 排针接 ESP32 开发板。复用 ../v7/build_pcb.py
用法与依赖同 v7: build_mini.py place | route | finish"""
import json, math, os, sys
sys.dont_write_bytecode = True
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, os.path.join(HERE, '..', 'v7'))
import build_pcb as B
B.HERE = HERE; B.WORK = os.environ.get('WORK', os.path.join(HERE, 'work')); B.W, B.H = 108.0, 78.0; B.mech = lambda b: []
CY = -33.0                                                  # 键区中心 y; 顶部对齐结构件, 底部多出 12mm 放排针
sys.path.insert(0, os.path.join(B.ROOT, '02-结构图纸/v7')); import design as D


def place():
    g = B.load_5c(); C = {c['ref']: c for c in g['comps']}; pads, comps = [], []
    pit = D.P['pitch']; o = D.mag_x(2) - D.HALL_IN
    halls = [(-1.5 * pit, .5), (-.5 * pit, .5), (.5 * pit, .5), (1.5 * pit, .5), (-1.5 * pit, -.5), (-.5 * pit, -.5), (pit - o, -.5), (pit + o, -.5)]
    # 通道就近分配: 4051 引脚 13,14,15,12 朝上排; 1,5,2,4 朝下排
    chan = {0: '12', 1: '13', 2: '14', 3: '15', 4: '4', 5: '5', 6: '1', 7: '2'}
    def add(ref, src, x, y, side, nets, rot=0):
        c = C[src]; comps.append(dict(ref=ref, x=x, y=y, side=side, angle=(c['angle'] + rot) % 360))
        for p in g['pads']:
            if p['ref'] != src: continue
            dx, dy = p['x'] - c['x'], p['y'] - c['y']; a = p['angle'] + rot
            if rot: dx, dy = -dy, dx
            if side == 'B' and not p['hole_t']: dx = -dx
            w, h = (p['h'], p['w']) if a % 180 == 90 else (p['w'], p['h'])
            pads.append(dict(ref=ref, num=p['num'], net=nets[p['num']], x=x + dx, y=y + dy, w=w, h=h, shape='R' if p['shape'] == 'RECT' else 'O', side='*' if p['hole_t'] else side, hole=p['hole_d'], slot=0))
    for i, (x, r) in enumerate(halls):
        add(f'H{i + 1:02d}', 'H01', 54 + x, CY + r * pit, 'T', {'1': '3V3', '2': 'GND', '3': f'HO{i}'})
    n = {'3': 'OUT', '6': 'EN', '7': 'GND', '8': 'GND', '16': '3V3', '11': 'MUX_A', '10': 'MUX_B', '9': 'MUX_C'}; n.update({p: f'HO{i}' for i, p in chan.items()})
    add('U101', 'U101', 54, CY, 'B', n)
    add('C_M3', 'C_M3', 64, CY + 2, 'B', {'1': '3V3', '2': 'GND'}); add('C_M1', 'C_M1', 40, -58, 'B', {'1': '3V3', '2': 'GND'})
    pins = ['3V3', 'GND', 'OUT', 'MUX_A', 'MUX_B', 'MUX_C', 'EN']
    for i, net in enumerate(pins):
        pads.append(dict(ref='J2', num=str(i + 1), net=net, x=54 + (i - 3) * 2.54, y=-73, w=1.7, h=1.7, shape='R' if i == 0 else 'O', side='*', hole=1.0, slot=0))
    comps.append(dict(ref='J2', x=54, y=-73, side='B', angle=0))
    for i, (x, y) in enumerate(((5, -5), (103, -5), (5, -61), (103, -61))):
        pads.append(dict(ref=f'H{i + 1}', num='', net='', x=x, y=y, w=3.2, h=3.2, shape='O', side='*', hole=3.2, slot=0, npth=True)); comps.append(dict(ref=f'H{i + 1}', x=x, y=y, side='B', angle=0))
    b = dict(pads=pads, comps=comps, tracks=[], vias=[]); B.stitch(b); os.makedirs(B.WORK, exist_ok=True)
    json.dump(b, open(os.path.join(B.WORK, 'board.json'), 'w')); B.dsn(b)
    print(f"元件 {len(comps)}  电源孔 {len(b['vias'])}")


if __name__ == '__main__':
    import export; export.OUT = os.path.join(HERE, 'gerber'); export.NAME, export.TITLE, export.TPOS = 'mini', 'KEYCORE-MINI', (22, -72)
    {'place': place, 'route': B.route, 'finish': B.finish}[sys.argv[1]]()
