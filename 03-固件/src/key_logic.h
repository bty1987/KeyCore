// 按键判定逻辑：与硬件无关，电脑上可直接测试（03-固件/test/run.sh）
#pragma once
#include <stdint.h>

struct KeyCfg {
  float press_mv   = 30;    // 触发阈值
  float release_mv = 20;    // 释放阈值（须小于触发）
  int   flip       = 1;     // 磁铁整体装反时设为 -1
};

// 单路霍尔：delta 为“按下方向”的变化量（mV），零点自动跟踪温漂
struct Hall {
  float base = 0, delta = 0;
  uint32_t reverse_n = 0;
  void reset(float mv) { base = mv; delta = 0; reverse_n = 0; }
  void feed(float mv, int sign, bool key_down, const KeyCfg &c) {
    delta = (mv - base) * sign * c.flip;
    // 只在没按下、且变化很小时跟踪，避免把慢按当成温漂
    if (!key_down && delta < c.release_mv * 0.5f && delta > -c.release_mv) base += (mv - base) * 0.002f;
    // 明显向反方向偏：说明零点是在“按着键”时取的，持续 50 次就重取
    if (delta < -c.release_mv) { if (++reverse_n >= 50) reset(mv); } else reverse_n = 0;
  }
};

// 一个键（1 或 2 路霍尔，取变化较大的一路），连续 2 次才改变状态
struct Key {
  bool down = false;
  uint8_t cnt = 0;
  bool update(float d, const KeyCfg &c) {      // 返回状态是否变化
    bool want = down ? d > c.release_mv : d >= c.press_mv;
    if (want == down) { cnt = 0; return false; }
    if (++cnt < 2) return false;
    down = want; cnt = 0; return true;
  }
};
