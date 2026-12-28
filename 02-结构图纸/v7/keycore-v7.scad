// KeyCore v7 四层模型。尺寸全部来自 params.scad（由 design.py 生成），不要在这里写死尺寸
// 导出单件: -D 'part="plate"'；可选值见文件末尾
include <params.scad>
part = "assembly";
wu    = 1;        // part="cap" 时的键宽
press = 0;        // 装配图里键帽按下量
e = 0.01;

z_scr_top = -gap_screen;
z_scr_bot = z_scr_top - screen_t;
z_pcb_top = z_scr_bot - gap_pcb;
z_pcb_bot = z_pcb_top - pcb_t;
z_in  = z_pcb_bot - bay_h;          // 底壳内底面
z_out = z_in - base_t;
cap_top = plate_t + travel + lip_t;
usb_x = 150.2;

module rr(w, d, r, h) linear_extrude(h) offset(r, $fn=32) offset(delta=-r) square([w, d], center=true);
module slot(h) linear_extrude(h) hull() for (s=[-1,1]) translate([0, s*(slot_l-slot_w)/2]) circle(d=slot_w, $fn=24);
function type(w) = [for (c = cap_types) if (c[0] == w) c][0];

// ---------- 键帽 ----------
module cap(w = 1) {
  t = type(w); sw = w*pitch - stem_cut;
  depth = cap_mag_t + cap_mag_inset;
  difference() {
    union() {
      rr(sw, stem_d, stem_r, plate_t + travel + e);
      translate([0,0,plate_t + travel]) rr(w*pitch - lip_cut, lip_d, 2, lip_t);
    }
    for (s=[-1,1]) translate([s*(sw/2 - depth), 0, t[1]]) rotate([0, s*90, 0])
      cylinder(d=cap_mag_d + mag_fit, h=depth + 1, $fn=40);
    if (t[2] == 4) for (s=[-1,1]) translate([0, s*(stem_d/2 - depth), t[1]]) rotate([-s*90, 0, 0])
      cylinder(d=cap_mag_d + mag_fit, h=depth + 1, $fn=40);
  }
}
module key_hole(w) translate([0,0,-1]) rr(w*pitch - stem_cut + 2*hole_gap, stem_d + 2*hole_gap, hole_r, plate_t + 2);
module rib_slot(fb) translate([0,0,-1]) rotate(fb ? 90 : 0) slot(1 + rib_z + rib_mag_d/2 + 0.05);

// ---------- 厚板 ----------
module plate() difference() {
  translate([pcb_w/2, pcb_d/2, 0]) rr(plate_w, plate_d, 5, plate_t);
  for (k = keys) translate([k[0], k[1], 0]) key_hole(k[2]);
  for (r = ribs) translate([r[0], r[1], 0]) rib_slot(r[2]);
  for (s = screws) translate([s[0]-pcb_ox, s[1]-pcb_oy, -1]) cylinder(d=3.2, h=plate_t+2, $fn=24);
}

// ---------- 屏 / PCB 占位 ----------
module screen() translate([(pcb_w-screen_w)/2, 0, z_scr_bot]) cube([screen_w, screen_d, screen_t]);
module pcb() {
  difference() {
    translate([0,0,z_pcb_bot]) cube([pcb_w, pcb_d, pcb_t]);
    for (m = mounts) translate([m[0], m[1], z_pcb_bot-1]) cylinder(d=2.7, h=pcb_t+2, $fn=24);
  }
  for (h = halls) translate([h[0]-1.5, h[1]-1.3, z_pcb_top]) cube([3, 2.6, hall_h]);
  translate([280.2-9, pcb_d-22.2-12.8, z_pcb_bot-3.2]) cube([18, 25.6, 3.2]);     // ESP32 在背面
  translate([usb_x-4.5, pcb_d-7.4, z_pcb_bot-3.3]) cube([9, 7.4, 3.3]);           // USB-C 在背面
}

// ---------- 压框 ----------
module ring(h) linear_extrude(h) difference() {
  square([pcb_w, screen_d]);
  translate([ring_w, ring_w]) square([pcb_w-2*ring_w, screen_d-2*ring_w]);
  for (m = mounts) translate([m[0], m[1]]) circle(d=4, $fn=24);
}
module ring_lower() translate([0,0,z_pcb_top]) ring(gap_pcb);
module ring_upper() translate([0,0,z_scr_top]) ring(gap_screen - foam);          // 上面再贴 foam 厚的泡棉

// ---------- 底壳 ----------
module shell() difference() {
  union() {
    difference() {
      translate([pcb_w/2, pcb_d/2, z_out]) rr(plate_w, plate_d, 5, -z_out);
      translate([wall-pcb_ox, wall-pcb_oy, z_in]) cube([plate_w-2*wall, plate_d-2*wall, 100]);
    }
    for (m = mounts) translate([m[0], m[1], z_in-e]) {
      cylinder(d=7, h=bay_h+e, $fn=32);
      cylinder(d=2.4, h=bay_h+pcb_t+0.3, $fn=24);       // 定位销，PCB 靠压框夹紧，不用螺丝
    }
  }
  for (s = screws) translate([s[0]-pcb_ox, s[1]-pcb_oy, -14]) cylinder(d=2.5, h=15, $fn=24);
  translate([usb_x-8, pcb_d, z_pcb_bot-1.65-5]) cube([16, 20, 10]);              // USB-C
  translate([40, pcb_d, z_in+1]) cube([70, 20, 8]);                               // HDMI / 屏供电
  for (y = [50, 95, 140]) translate([60, y, z_out-1]) cube([180, 4, base_t+2]);   // 散热
}
module caps(p) for (k = keys) translate([k[0], k[1], -p]) cap(k[2]);

// ---------- 第 1 关台架 ----------
module legs(L, W) for (x=[-1,1], y=[-1,1]) translate([x*(L/2-4), y*(W/2-4), -gap_screen]) cylinder(d=7, h=gap_screen+e, $fn=32);
module jig_frame_1u() { L = 3*pitch+20; W = 36;
  difference() { union() { rr(L, W, 3, plate_t); legs(L, W); }
    for (i=[-1:1]) translate([i*pitch,0,0]) key_hole(1);
    for (i=[-1.5:1:1.5]) translate([i*pitch,0,0]) rib_slot(0); } }
module jig_frame_space() { L = 6.25*pitch+20; W = 36;
  difference() { union() { rr(L, W, 3, plate_t); legs(L, W); }
    key_hole(6.25);
    for (s=[-1,1]) { translate([s*6.25*pitch/2,0,0]) rib_slot(0); translate([0,s*pitch/2,0]) rib_slot(1); } } }
hall_body = 1.6;                                    // TO-92 平放厚度
module jig_base() { drop = gap_pcb - hall_h; h = drop + hall_body + 3;
  difference() { rr(90, 50, 3, h);
    translate([-20, -2.5, h-drop-hall_body]) cube([70, 5, 20]);
    for (x=[-15:5:15]) translate([x-0.2, 4, h-0.5]) cube([0.4, x==0 ? 9 : 5, 1]); } }
module jig_shims() for (i=[0:4]) translate([i*24, 0, 0]) difference() {   // 厚 2.8/2.3/1.8/1.3/0.8 -> 按下 0/0.5/1/1.5/2
  rr(21, 21, 1, travel - i*0.5);
  translate([-7.9, -7.9, -1]) cube([15.8, 30, 8]); }

if (part == "cap") cap(wu);
if (part == "plate") plate();
if (part == "shell") translate([0,0,-z_out]) shell();
if (part == "ring_lower") ring(gap_pcb);
if (part == "ring_upper") ring(gap_screen - foam);
if (part == "jig_frame_1u") jig_frame_1u();
if (part == "jig_frame_space") jig_frame_space();
if (part == "jig_base") jig_base();
if (part == "jig_shims") jig_shims();
if (part == "assembly" || part == "section") {
  intersection() {
    union() {
      color([.75,.9,1,.5]) plate();
      color([.95,.95,.95]) caps(press);
      color([.15,.15,.2]) screen();
      color([.1,.5,.25]) pcb();
      color([.9,.6,.2]) { ring_lower(); ring_upper(); }
      color([.45,.45,.5]) shell();
    }
    if (part == "section") translate([-20, 16.288, -60]) cube([400, 400, 120]);
    else translate([-50,-50,-60]) cube([500,400,120]);
  }
}
// 干涉检查用: 交集应为空
module others(n) { if (n!=0) plate(); if (n!=1) screen(); if (n!=2) pcb(); if (n!=3) ring_lower(); if (n!=4) ring_upper(); if (n!=5) shell(); }
if (part == "hit_caps_rest")  intersection() { caps(-0.02); union() { plate(); screen(); ring_upper(); shell(); } }
if (part == "hit_caps_press") intersection() { caps(travel-0.02); union() { plate(); screen(); ring_upper(); shell(); } }
if (part == "hit_screen") intersection() { translate([0,0,0]) scale([1,1,1]) screen(); union() { plate(); pcb(); shell(); } }
if (part == "hit_pcb")    intersection() { pcb(); union() { shell(); translate([0,0,0.01]) ring_lower(); } }
if (part == "hit_shell")  intersection() { shell(); union() { translate([0,0,0.01]) plate(); ring_lower(); ring_upper(); } }
if (part == "hit_ring")   intersection() { union() { translate([0,0,0.01]) ring_upper(); translate([0,0,-0.01]) ring_lower(); } union() { plate(); screen(); } }
