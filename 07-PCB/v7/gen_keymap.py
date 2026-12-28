#!/usr/bin/env python3
"""键位表生成: keymap-v7.csv(霍尔->通道) + 显示层键名 -> 03-固件/src/keymap_v7.h"""
import csv, os, re, sys
ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', '..'); sys.path.insert(0, os.path.join(ROOT, '02-结构图纸/v7')); sys.dont_write_bytecode = True
import design as D
HID = {'Esc': '0x29', 'Minus': '0x2D', 'Equal': '0x2E', 'Backspace': '0x2A', 'Tab': '0x2B', 'LBracket': '0x2F', 'RBracket': '0x30', 'Backslash': '0x31', 'CapsLock': '0x39', 'Semicolon': '0x33', 'Quote': '0x34', 'Enter': '0x28', 'LShift': '0xE1', 'RShift': '0xE5', 'Comma': '0x36', 'Period': '0x37', 'Slash': '0x38', 'LCtrl': '0xE0', 'LGui': '0xE3', 'LAlt': '0xE2', 'Space': '0x2C', 'RAlt': '0xE6', 'Fn': 'HID_FN', 'Menu': '0x65', 'RCtrl': '0xE4', 'Ins': '0x49', 'Insert': '0x49', 'Home': '0x4A', 'PgUp': '0x4B', 'PageUp': '0x4B', 'Del': '0x4C', 'Delete': '0x4C', 'End': '0x4D', 'PgDn': '0x4E', 'PageDown': '0x4E', 'Up': '0x52', 'Down': '0x51', 'Left': '0x50', 'Right': '0x4F', 'A': '0x4', 'B': '0x5', 'C': '0x6', 'D': '0x7', 'E': '0x8', 'F': '0x9', 'G': '0xa', 'H': '0xb', 'I': '0xc', 'J': '0xd', 'K': '0xe', 'L': '0xf', 'M': '0x10', 'N': '0x11', 'O': '0x12', 'P': '0x13', 'Q': '0x14', 'R': '0x15', 'S': '0x16', 'T': '0x17', 'U': '0x18', 'V': '0x19', 'W': '0x1a', 'X': '0x1b', 'Y': '0x1c', 'Z': '0x1d', '1': '0x1e', '2': '0x1f', '3': '0x20', '4': '0x21', '5': '0x22', '6': '0x23', '7': '0x24', '8': '0x25', '9': '0x26', '0': '0x27'}
HID.update({f'M{i}': hex(0x67 + i) for i in range(1, 7)})          # M1~M6 -> F13~F18
FN = {str(i): hex(0x39 + i) for i in range(1, 10)}
FN.update({'0': '0x43', 'Minus': '0x44', 'Equal': '0x45', 'Backspace': '0x4C', 'I': '0x52', 'K': '0x51', 'J': '0x50', 'L': '0x4F', 'U': '0x4A', 'O': '0x4D', 'P': '0x4B', 'Semicolon': '0x4E', 'Esc': '0x35'})
t = open(os.path.join(ROOT, '04-显示层/keymap.html'), encoding='utf-8').read()
box = [(float(a) + float(c) / 2, float(b) + float(d) / 2, n) for a, b, c, d, n in
       re.findall(r'class="key[^"]*" style="left:([\d.]+)px;top:([\d.]+)px;width:([\d.]+)px;height:([\d.]+)px" data-k="([^"]+)"', t)]
sx, sy, x0 = 1920 / D.P['active_w'], 1080 / D.P['active_d'], (D.P['pcb_w'] - D.P['active_w']) / 2
name = {}
for k in D.KEYS:
    px, py = (k['x'] - x0) * sx, (D.P['active_front'] + D.P['active_d'] - k['y']) * sy
    b = min(box, key=lambda b: abs(b[0] - px) + abs(b[1] - py)); assert abs(b[0] - px) + abs(b[1] - py) < 20; name[k['id']] = b[2]
assert len(set(name.values())) == 67
L = ['// 由 07-PCB/v7/gen_keymap.py 生成，勿手改', '#pragma once', '#include <stdint.h>', '#define HID_FN 0xFF', '',
     'struct KeyDef { const char *name; uint8_t hid; uint8_t fn; };', '// fn = 按住 Fn 时的键码，0 = 无', 'static const KeyDef KEYS[67] = {']
L += [f'  {{"{name[i]}", {HID[name[i]]}, {FN.get(name[i], 0)}}},   // {i}' for i in range(1, 68)]
L += ['};', '', 'struct HallDef { uint8_t mux, ch, key; int8_t sign; };   // mux 0..8 = U101..U109, key = KEYS 下标', 'static const HallDef HALLS[72] = {']
for x in csv.DictReader(open(os.path.join(ROOT, '07-PCB/v7/keymap-v7.csv'))):
    L.append(f"  {{{int(x['en']) - 1}, {x['channel']}, {int(x['key_no']) - 1}, {int(x['signal_sign'])}}},   // {x['hall_ref']} {x['mux']}.{x['mux_pin']}")
open(os.path.join(ROOT, '03-固件/src/keymap_v7.h'), 'w').write('\n'.join(L + ['};', '']))
