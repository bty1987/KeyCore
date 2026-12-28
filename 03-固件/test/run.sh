#!/bin/sh
# 在电脑上测试按键判定逻辑
d=$(mktemp -d) && c++ -std=c++17 -Wall -o "$d/t" "$(dirname "$0")/test_logic.cpp" && "$d/t"
