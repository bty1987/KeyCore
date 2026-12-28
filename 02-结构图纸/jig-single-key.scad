// 单键台架：键帽 / 三孔框 / 霍尔底座 / 行程垫片
// 配套步骤：06-测试记录/单键台架-物料与测试步骤.md
// 导出单件：-D 'part="cap"'（cap / frame / base / shims）
// 坐标：框底面 z=0；静止时键帽底面与框底面齐平
part = "all";

pitch  = 19.05;
stem   = 15.4;            // 键帽下段边长
hole   = 16.0;            // 框孔边长（单边间隙 0.3）-> 隔墙 3.05
frame_t = 9;
travel = 3.0;             // 帽沿压到框面即到底，不会碰屏
cap_top = 18.0;           // 帽沿边长
lip_t  = 1.5;
gap_screen = 4.0;         // 框底到屏面

mag_z  = 2.05;            // 帽磁、墙磁静止时同高
cap_mag_d = 4.1;          // 帽磁 Ø4x2，留 0.1
cap_mag_depth = 2.5;      // 磁铁推到底后外端缩进 0.5，磁心在 ±6.2
rib_d  = 3.0;             // 墙磁直径（换规格时改这两个数）
rib_t  = 1.0;             // 墙磁厚度

hall_drop = 1.5;          // 屏背面到霍尔顶面
hall_body = 1.6;          // 霍尔平放厚度（TO-92 约 1.6，SOT-23 改 1.1）

module rsq(w, d, r, h) linear_extrude(h) offset(r) offset(delta=-r) square([w, d], center=true);

module cap() difference() {
  union() {
    rsq(stem, stem, 1.2, frame_t + travel + 0.01);
    translate([0, 0, frame_t + travel]) rsq(cap_top, cap_top, 2, lip_t);
  }
  for (s = [-1, 1]) translate([s*(stem/2 - cap_mag_depth), 0, mag_z])
    rotate([0, s*90, 0]) cylinder(d=cap_mag_d, h=cap_mag_depth + 1, $fn=48);
}

module frame() {
  L = 3*pitch + 20; W = 36;
  difference() {
    union() {
      rsq(L, W, 3, frame_t);
      for (x = [-1, 1], y = [-1, 1])
        translate([x*(L/2 - 4), y*(W/2 - 4), -gap_screen]) cylinder(d=7, h=gap_screen + 0.01, $fn=32);
    }
    for (i = [-1:1]) translate([i*pitch, 0, -1]) rsq(hole, hole, 1.5, frame_t + 2);
    // 墙磁槽：自底面装入的盲槽
    for (i = [-1.5:1:1.5]) translate([i*pitch - (rib_t+0.2)/2, -(rib_d+0.2)/2, -1])
      cube([rib_t + 0.2, rib_d + 0.2, 1 + mag_z + rib_d/2 + 0.1]);
  }
}

module base() difference() {
  h = hall_drop + hall_body + 3;
  rsq(90, 50, 3, h);
  translate([-20, -2.5, h - hall_drop - hall_body]) cube([70, 5, 20]);   // 霍尔滑槽，引脚从 +x 端出
  for (x = [-15:5:15]) translate([x - 0.2, 4, h - 0.5]) cube([0.4, x == 0 ? 9 : 5, 1]);  // 每 5mm 一刻线，长线为中心
}

// U 形行程垫片：垫在帽沿下，垫片厚 t -> 实际按下 3-t
module shims() for (i = [1:5]) translate([i*28, 0, 0]) difference() {
  rsq(21, 21, 1, i*0.5);   // 不能碰到邻键下段
  translate([-7.9, -7.9, -1]) cube([15.8, 30, 5]);
}

if (part == "cap") cap();
else if (part == "frame") frame();
else if (part == "base") base();
else if (part == "shims") shims();
else { frame(); for (i=[-1:1]) translate([i*pitch,0,0]) cap(); translate([0,-70,0]) base(); translate([-84,60,0]) shims(); }
