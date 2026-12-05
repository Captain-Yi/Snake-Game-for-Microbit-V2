# Copyright (c) 2026 TANG Jiayi, JIANG Nan, LIU Siyan, ZHOU Chengcheng
# Licensed under the GNU General Public License v3.0 (GPL-3.0)

# Example per-board calibration file.
#
# Copy this file to calib.py in the same folder as main.py, then change the
# numbers to the ones printed by tools/calibrate. main.py picks them up
# automatically; without calib.py it falls back to the defaults in the source.
#
# The file lives on the micro:bit, so it has to be sent to the board together
# with the program.

XC = 512      # rest reading of the X axis (stick released)
YC = 512      # rest reading of the Y axis (stick released)
DEAD = 70     # dead zone: offsets smaller than this are ignored
XF = 0        # 1 = reverse the X axis
YF = 0        # 1 = reverse the Y axis (many GamePad sticks are inverted)
