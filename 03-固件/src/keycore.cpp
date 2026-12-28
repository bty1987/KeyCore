// KeyCore v7 正式固件：72 路霍尔扫描 -> 67 键 -> USB 键盘；同时从串口输出 on:/off: 给显示层
// 编译: pio run -e keycore      烧录: 按住 BOOT 插 USB, pio run -t upload -e keycore
// 串口命令: c 重取零点 | m 打印各键变化量 | t <触发mV> <释放mV> | f 极性整体翻转 | r 扫描频率
#include <Arduino.h>
#include <Preferences.h>
#include <USB.h>
#include <USBHIDKeyboard.h>
#include "key_logic.h"
#include "keymap_v7.h"

static const int PIN_ADC = 4, PIN_A = 5, PIN_B = 6, PIN_C = 7, PIN_LED = 38;
static const int PIN_EN[9] = {8, 9, 10, 11, 12, 13, 14, 15, 16};   // 低有效
static const uint32_t SETTLE_US = 15;

static USBHIDKeyboard kbd;
static Preferences nvs;
static KeyCfg cfg;
static Hall halls[72];
static Key keys[67];
static uint8_t sent[67];            // 按下时发出的键码，松开时发同一个，避免中途松 Fn 卡键
static bool fn_down = false;
static uint32_t scans = 0;

static float read_hall(int i) {
  const HallDef &h = HALLS[i];
  for (int m = 0; m < 9; m++) if (m != h.mux) digitalWrite(PIN_EN[m], HIGH);
  digitalWrite(PIN_A, h.ch & 1); digitalWrite(PIN_B, h.ch >> 1 & 1); digitalWrite(PIN_C, h.ch >> 2 & 1);
  digitalWrite(PIN_EN[h.mux], LOW);
  delayMicroseconds(SETTLE_US);
  analogReadMilliVolts(PIN_ADC);    // 弃首样
  return (analogReadMilliVolts(PIN_ADC) + analogReadMilliVolts(PIN_ADC)) / 2.0f;
}

static void calibrate() {
  for (int i = 0; i < 72; i++) {
    float s = 0;
    for (int k = 0; k < 16; k++) s += read_hall(i);
    halls[i].reset(s / 16);
    if (halls[i].base < 1000 || halls[i].base > 2300)
      Serial.printf("WARN 霍尔 U10%d ch%d (%s) 静止 %.0fmV，不正常\n", HALLS[i].mux + 1, HALLS[i].ch, KEYS[HALLS[i].key].name, halls[i].base);
  }
}

static void emit(int k, bool down) {
  const KeyDef &d = KEYS[k];
  Serial.printf("%s:%s\n", down ? "on" : "off", d.name);
  if (d.hid == HID_FN) { fn_down = down; return; }
  if (down) {
    sent[k] = (fn_down && d.fn) ? d.fn : d.hid;
    kbd.pressRaw(sent[k]);
  } else kbd.releaseRaw(sent[k]);
}

static void command() {
  static char buf[32]; static int n = 0;
  while (Serial.available()) {
    char ch = Serial.read();
    if (ch != '\n' && ch != '\r') { if (n < 31) buf[n++] = ch; continue; }
    buf[n] = 0; n = 0;
    float a, b;
    if (buf[0] == 'c') { calibrate(); Serial.println("零点已重取"); }
    else if (buf[0] == 'm') for (int i = 0; i < 72; i++) Serial.printf("%s:%.0f%c", KEYS[HALLS[i].key].name, halls[i].delta, i % 12 == 11 ? '\n' : ' ');
    else if (buf[0] == 'f') { cfg.flip = -cfg.flip; nvs.putInt("flip", cfg.flip); calibrate(); Serial.printf("极性 %d\n", cfg.flip); }
    else if (buf[0] == 'r') { Serial.printf("累计 %u 轮 / %u ms\n", scans, millis()); }
    else if (sscanf(buf, "t %f %f", &a, &b) == 2 && b > 5 && a > b) {
      cfg.press_mv = a; cfg.release_mv = b; nvs.putFloat("press", a); nvs.putFloat("rel", b); Serial.println("阈值已保存");
    } else if (buf[0]) Serial.println("c | m | t <触发> <释放> | f | r");
  }
}

void setup() {
  for (int p : {PIN_A, PIN_B, PIN_C, PIN_LED}) pinMode(p, OUTPUT);
  for (int p : PIN_EN) { pinMode(p, OUTPUT); digitalWrite(p, HIGH); }
  analogReadResolution(12);
  nvs.begin("keycore");
  cfg.press_mv = nvs.getFloat("press", 30); cfg.release_mv = nvs.getFloat("rel", 20); cfg.flip = nvs.getInt("flip", 1);
  Serial.begin(115200);
  kbd.begin(); USB.productName("KeyCore v7"); USB.begin();
  delay(500);
  calibrate();
  digitalWrite(PIN_LED, LOW);        // LED 正极接 3V3, 低电平点亮
}

void loop() {
  static float d[67];
  for (int k = 0; k < 67; k++) d[k] = -1e6;
  for (int i = 0; i < 72; i++) {
    int k = HALLS[i].key;
    halls[i].feed(read_hall(i), HALLS[i].sign, keys[k].down, cfg);
    if (halls[i].delta > d[k]) d[k] = halls[i].delta;
  }
  for (int k = 0; k < 67; k++) if (keys[k].update(d[k], cfg)) emit(k, keys[k].down);
  scans++;
  command();
}
