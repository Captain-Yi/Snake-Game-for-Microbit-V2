# Snake Game for micro:bit v2
# Copyright (C) 2026 TANG Jiayi, JIANG Nan, LIU Siyan, ZHOU Chengcheng
#
# This file is free software: you can redistribute it and/or modify it under
# the terms of the GNU General Public License as published by the Free
# Software Foundation, version 3 of the License.
#
# It is distributed in the hope that it will be useful, but WITHOUT ANY
# WARRANTY; without even the implied warranty of MERCHANTABILITY or FITNESS
# FOR A PARTICULAR PURPOSE. See the GNU General Public License for details.
#
# You should have received a copy of the GNU General Public License along
# with this program. If not, see <https://www.gnu.org/licenses/>.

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
