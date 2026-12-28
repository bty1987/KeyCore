# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

KeyCore 是 67 键磁轴透明屏幕键盘的硬件项目（ESP32-S3 + 霍尔 + 13.3" 屏）。仓库同时包含固件、OpenSCAD 结构、立创EDA 交付物和过程文档，没有 lint，检查靠下列脚本。文档、注释、提交信息均用中文。

## 常用命令

```bash
# 固件（在 03-固件/ 下执行；两个 env 各编译一个源文件）
pio run -e bringup                                             # 仅编译：收板自检 src/main.cpp
pio run -t upload -e bringup && pio run -t monitor -e bringup  # 烧录 + 串口 115200
pio run -e keycore                                             # v7 正式固件；判定逻辑的电脑端测试：sh 03-固件/test/run.sh
pio run -e p0-single-key                                       # 单路霍尔读数（GPIO4），单键台架在用

# 现行结构设计 v7（仓库根目录执行）：参数验算 + 四层干涉检查，退出码 0 为通过
python3 02-结构图纸/v7/verify.py

# 旧版结构（仅供查阅；openscad 不在 PATH）
/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD -o <输出>.stl 02-结构图纸/thickplate-v6.scad
/Applications/OpenSCAD.app/Contents/MacOS/OpenSCAD -D 'part="cap"' -o <输出>.stl 02-结构图纸/jig-single-key.scad  # 台架件：cap/frame/base/shims
python3 02-结构图纸/gen-v6.py    # 从 thickplate-v4.scad 读孔位，直接覆盖 thickplate-v6.scad

# 立创EDA 自动化（easyeda-agent，命令名是 easyeda；需要 EDA 已打开并装有连接器扩展）
easyeda health
```

- 进不了下载模式：按住 BOOT(SW1) 再插 USB。
- 固件的"测试"是上电实测，步骤和判据见 `06-测试记录/收板上电自检-20261014.md`。
- FreeRouting 1.9.0 用 `/opt/homebrew/opt/openjdk/bin/java` 可跑（系统自带的 `/usr/bin/java` 是空壳）。

## 整体架构

数据流：**EDA 实测霍尔位 → `thickplate-v4.scad` 的 `frame_holes` → v6 厚板 / 键帽 / 订购图**。改键位要沿这条链同步，不能只改其中一处。

层叠（自上而下）：键帽块（侧壁嵌磁铁）→ 9mm 亚克力厚板（67 孔打穿）→ 4mm 悬浮气隙 → 屏 2.5mm → 空气隙 2.6mm → PCB 1.6mm → 底壳。霍尔隔着屏幕感应键帽磁铁。详细尺寸见 `07-PCB/output/设计说明-KeyCore总装-20261007.md`。

采样链：67 × HAL49ESO → 9 × 74HC4051（U101~U109）→ 汇聚到单个 ADC 脚。固件逐片拉低 EN、切地址、弃首样、再取均值。

| 功能 | GPIO |
|---|---|
| ADC（3c 网络名 Z_F，5c 并入 Z_COM） | 4 |
| MUX_A/B/C | 5/6/7 |
| EN_1~EN_9（低有效，对应 U101~U109） | 8~16 |
| LED1 | 38 |
| 1-Wire（J2 未装，搜不到设备要静默跳过，禁止死等） | 21 |
| Octal PSRAM 占用，禁用 | 35/36/37 |

- 模组是 N4R8（4MB Flash + 8MB Octal PSRAM），`memory_type` 必须是 `qio_opi`，否则认不到 PSRAM。
- 5c 中 K53 接在 U106 的 4 脚，即 EN_6 组（3c 实物上 K53 悬空）。归档的 `立创EDA布线进度.md` 里"EN_2 组"的说法有误。
- 正式固件是 `keycore.cpp`（只适配 v7 板，未上板验证）；`main.cpp` 只输出 EN × 通道矩阵。
- 模组只有 4MB 闪存，分区表必须用 `default.csv`，不写会默认 8MB 布局。

## 坐标系

- **霍尔位的唯一权威是 EDA 工程实测值**，孔心 = 霍尔位。`pcb-hall-positions.csv` 的 x/y 已过时，只有 `w_u` 键宽列可用。
- scad 厚板帧：`y_scad = 192 + EDA_y_mm`，y 向上，EDA 的 y 为负值。
- `总装设计说明` 用左上角原点、y 向下。引用坐标前先确认所在帧。

## 现行设计：v7

`02-结构图纸/v7/` 是四层结构的现行设计，流程、关卡判据见其 `README.md`。尺寸只在 `design.py` 里改，`params.scad` 和 `hall-positions-v7.csv` 由它生成；改完必须跑 `verify.py`。键位取自 `thickplate-v4.scad`。

- 与下文旧版不同处：行程 2.8、帽磁 Ø4×3、屏到 PCB 1.6、外形 318×210、72 颗霍尔（≥2u 的 5 个宽键各两颗）。
- 当前在第 1 关（台架），v7 全部图纸已出但无实物验证；资料索引在 `00-文档/v7资料总览.md`。
- v7 PCB 由 `07-PCB/v7/build_pcb.py` 生成（没有 EDA 工程），正面只有霍尔，9 片多路开关分散布置，通道表是 `keymap-v7.csv`。**链条**：`design.py` → `build_pcb.py place/route/finish` → `gerber_check.py` → `gen_keymap.py` → 编译固件，前面变了后面都要重跑。下文 5c 的位号、通道对应不适用于 v7。

## 版本现状（v7 之前）

- **已到货的实物是 v43b-3c，这一版已失败，不值得救成整机。** 可飞线救成 8 键测试板，见 `06-测试记录/老板子3c拯救/`。 从 `07-PCB/output/gerber_3c/` 的 Gerber 复核出三处开路：GND（116 个）和 3V3（94 个）贴片焊盘没有接到内层平面，文档所称的缝合孔不在 Gerber 里；ADC 脚的 `Z_F` 没有连到多路开关输出 `Z_COM`；K53 悬空。当时 DRC 报过 GND 未连接，被误判为"引擎幽灵"。
- **v43b-5c 是下单之后才封板的工程**（`07-PCB/output/final/ProPrj_KeyCore-v43b-5c_2026-10-17.epro2`），工程数据里上述三处已补，GND/3V3 贴片焊盘均已接走线或过孔。仍有两类同层重叠待在 EDA 里核对：顶层 y≈-14.6 的 3V3 横线（x 8~95.5）与 EN_1~EN_7 的线段，以及 USB_DP/USB_DN 各线段（3 处）。尚未导出 Gerber 复核，**不能直接下单**。
- 厚板最新为 `thickplate-v6.scad`（底面 73 个磁铁盲槽），但**现有模型有错，不能直接拿去 CNC**：`through_hole` 把键宽也用在了 y 向（v4 用的是固定的 `hole_sq`），宽键孔变成大方孔；`mag_pockets` 重复偏移了半个槽宽；槽宽 2.2mm 大于 1u 键孔间 1.4mm 的隔墙。`gen-v6.py` 的模板有同样的问题，要一起改。`02-结构图纸/README.md` 和 `厚板订购图-V6-打穿版` 仍描述 v4 磁道方案，两处的"V6"不是同一个东西。
- `chassis-v3.2.scad` 仍是旧外形尺寸，待按 300×192 重做。
- `01-方案/`、`99-归档/` 是历史存档，不作为现行依据。

## 磁路与当前阶段（2026-12-28）

P0 的 +1023mV 是**空气中直测**，没有屏幕和亚克力，隔屏信号尚未实测（`01-方案/` 存档仍误写为"隔屏已实锤"）。现行设计两颗侧磁同向，在键中心互相抵消，霍尔几乎没有信号。

待验证的新方案，用户要求键帽中间不放磁铁：

- 同一键帽两颗侧磁镜像（同一磁极都朝外），相邻键极性交替；隔墙磁铁与两侧帽磁相吸，负责回弹和防脱。
- 键帽下段缩到 15.4mm 让隔墙够厚，总高约 13.5mm，顶部帽沿在按下 3mm 时压住板面，避免碰屏。
- 1u 键霍尔留在键中心；15 个宽键的霍尔要移到一侧磁铁内侧约 3mm，届时"孔心 = 霍尔位"对宽键不再成立。
- ESP32 模组高约 3.1mm（待实测），大于屏下 2.6mm 气隙，改板时高元件应移到背面。

以上磁场和力都是理想模型估算，由单键台架裁决：`02-结构图纸/jig-single-key.scad` 和 `06-测试记录/单键台架-物料与测试步骤.md`。**台架通过前，不下单 PCB、厚板和整套键帽。** 通过后先做 3×3 小样，再改第二版 PCB。

## 铁律

- 以下方案永久废弃，不得出现在新文件中：孔底磁铁、底面中心感应、盖板穿脖子。唯一方案是侧面磁铁（见 `00-文档/项目禁词与铁律.md`）。
- 嘉立创按图生产不纠错，DFM 放行不等于设计正确；正确性以数据手册比对和实测为准。

## PCB 流程

现行流程是立创EDA 专业版 + `easyeda` CLI + FreeRouting，完整 SOP 和踩坑见 `07-PCB/output/画线总结-过程与经验-20261008.md`，动 PCB 前先读。最容易出错的几点：

- 导出的 DSN 要先删掉 GND/3V3 网络再交给 FreeRouting，否则会死锁；电源由内层平面承担。
- SES 只能导入净板，混入已有走线会产生大量重复过孔和短路。
- 导入后固定顺序：`pcb save` → `doc reload` → `pcb pour-rebuild` → `pcb drc`。
- 连接类 DRC 数字会随 reload 波动，但**不能因此忽略未连接报告**，3c 就是这样失败的。下单前必须对最终导出的 Gerber 运行 `python3 07-PCB/tools/gerber_check.py <Gerber 目录>`，结论须为通过，且逐个确认它列出的单引脚网络（3c 的 ADC 漏接就体现在这里）。
- EDA 重连后窗口 ID 会变，用 `--project` 定位比写死 `--window` 稳。

`07-PCB/tools/`：`meter_sim.py` 用第三方库 gerbonara 独立解析 Gerber，模拟万用表从 USB 量到每颗霍尔，与 `gerber_check.py` 互为复核；`gerber_check.py` 从 Gerber、钻孔和飞针网表重建连接，查开路短路，是下单前的验收依据，不查间距；`epru_extract.py`（`EPRU_PATH`/`GEO_OUT`）从 `.epro2` 解压出的 `.epru` 提取铜皮，`drc_local.py`（`GEO_PATH`）对其查间距，报告写到 `/tmp/eprj_probe/`（目录需先建好）。`drc_local.py` 不计内层平面，所以它报的 GND/3V3 断开没有意义。早期 KiCad 生成脚本、封装库和中间版工程已删除，可从提交 `9f71995` 取回。
