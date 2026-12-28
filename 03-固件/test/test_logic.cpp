#include "../src/key_logic.h"
#include "../src/keymap_v7.h"
#include <cassert>
#include <cstdio>
#include <cmath>
#include <set>
#include <string>
#include <cstdlib>
static KeyCfg c;
struct Sim { Hall h; Key k; int ev = 0; void step(float mv, int s = 1) { h.feed(mv, s, k.down, c); ev += k.update(h.delta, c); } };
int main() {
  { std::set<int> ch, ks; std::set<std::string> nm; int two = 0; int cnt[67] = {};
    for (auto &h : HALLS) { ch.insert(h.mux * 8 + h.ch); ks.insert(h.key); cnt[h.key]++; assert(h.mux < 9 && h.ch < 8 && (h.sign == 1 || h.sign == -1)); }
    for (int n : cnt) two += n == 2;
    for (auto &k : KEYS) { nm.insert(k.name); assert(k.hid); }
    assert(ch.size() == 72 && ks.size() == 67 && nm.size() == 67 && two == 5); puts("键位表: 72 通道不重复, 67 键齐全, 5 键双霍尔"); }
  { Sim s; s.h.reset(1650); srand(1); for (int i = 0; i < 100000; i++) s.step(1650 + rand() % 17 - 8); assert(s.ev == 0); puts("噪声 ±8mV 十万轮: 无误触发"); }
  { Sim s; s.h.reset(1650); for (int i = 0; i < 72000; i++) s.step(1650 + 60.f * i / 72000); assert(s.ev == 0); puts("温漂 60mV / 72000 轮: 无误触发");
    for (int i = 0; i < 20; i++) s.step(1710 + 65); assert(s.k.down); for (int i = 0; i < 20; i++) s.step(1710); assert(!s.k.down && s.ev == 2); puts("漂移后仍能正常按下、松开"); }
  { Sim s; s.h.reset(1650); for (int i = 0; i < 5000; i++) s.step(1650 - 65, -1); assert(s.k.down && s.ev == 1); puts("反极性键长按 5000 轮: 不丢键"); }
  { Sim s; s.h.reset(1650); for (int i = 0; i < 600; i++) s.step(1650 + 64.f * i / 600); assert(s.k.down); puts("慢按(约 3 秒)能触发"); }
  { Sim s; s.h.reset(1715); for (int i = 0; i < 200; i++) s.step(1650); assert(!s.k.down); for (int i = 0; i < 5; i++) s.step(1715); assert(s.k.down); puts("开机时按着键: 松开后自动恢复"); }
  { Sim s; s.h.reset(1650); s.step(1720); for (int i = 0; i < 10; i++) s.step(1650); assert(s.ev == 0); puts("单次尖峰: 不触发"); }
  puts("固件逻辑测试: 全部通过");
}
