# 07-PCB · PCB 工作目录

> **现行 PCB 是 `v7/`**，以下为旧版 3c/5c 记录。

流程：立创EDA 专业版 + easyeda-agent CLI + FreeRouting。

## 现状

- **v43b-3c（订单 Y4，已到货）：失败，不要复投。** GND/3V3 焊盘未接内层平面、ADC 未接多路开关、K53 悬空。
- **v43b-5c（未打板）**：上述三处在工程数据里已补，尚未导出 Gerber 复核；霍尔位还要随新磁路调整，**不能直接下单**。
- 第二版在单键台架和 3×3 小样通过后再做。

## 目录

- `output/final/`：3c 与 5c 的 EDA 工程文件
- `output/gerber_3c/`：3c 当时的下单包，仅供查故障
- `output/`：设计说明、BOM 绑定、打板清单、画线总结、订购图
- `tools/gerber_check.py`：**下单前必跑**，从 Gerber 查开路短路：`python3 07-PCB/tools/gerber_check.py <Gerber 目录>`
- `tools/epru_extract.py`、`tools/drc_local.py`：从 EDA 工程文件提取铜皮并查间距

早期 KiCad 生成脚本、封装库和中间版工程已删除，需要时从 git 历史取回（删除前的提交：`9f71995`）。
布线过程记录和旧下单清单在 `99-归档/v43b-布线过程/`。

## 坐标权威

EDA 实测霍尔位是唯一权威；`pcb-hall-positions.csv` 只有 `w_u` 键宽列可用。
