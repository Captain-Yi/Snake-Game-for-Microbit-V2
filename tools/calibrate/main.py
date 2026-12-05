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

# ============================================================
#  Stick calibration tool (standalone; flash the game back when done)
# ============================================================
# [What this program is for]
#   Measure the real numbers of your stick, to fill back into the game:
#     · centre -- what the reading actually is with the hand fully off
#               (theory says 512, but every stick is different)
#     · range  -- min and max when pushed all the way in each direction
#     · direction -- whether up/down/left/right are reversed
#
# [How to use it]
#   1. Flash all 3 .py files in this folder to the board (main.py + 2 screen drivers)
#      Note: flash only these 3, do not bring the game's main.py along
#
#   2. Phase 1 (first 3 seconds): do not touch the stick at all
#      The sub-screen shows "1 KEEP STILL" and a countdown
#      The program averages this window to get the true centre
#
#   3. Phase 2: slowly push the stick through one full circle
#      up -> upper right -> right -> lower right -> down -> lower left -> left -> upper left -> back to centre
#      Push fully in every direction and pause for a moment
#      Lines 3 and 4 of the sub-screen show the range growing
#      The bottom line of the main screen shows the current push direction (to spot a flip)
#
#   4. Press DOWN -> the picture freezes, the sub-screen shows the numbers to copy
#      Press UP -> measure everything again
#
# [Note]
#   The centre is "the reading with the hand off", not "the midpoint of the range".
#   The two usually differ by a few counts, but the dead zone is centred on the rest point, so it is more accurate.
#
# ============================================================

from microbit import pin0, pin1, pin5, pin11, pin13, pin15, running_time, sleep
import ssd1306
from ssd1306 import (screen, set_address, initialize, clear_oled,
                     draw_screen, ADDR_3C, ADDR_3D)
from ssd1306_text import add_text

JOY_X = pin0            # stick X (left/right)
JOY_Y = pin1            # stick Y (up/down)
KEY_UP = pin13
KEY_DOWN = pin15
KEY_LEFT = pin5
KEY_RIGHT = pin11

# All four direction keys need pull-ups, otherwise the readings drift
for _p in (KEY_UP, KEY_DOWN, KEY_LEFT, KEY_RIGHT):
    _p.set_pull(_p.PULL_UP)

# Start each of the two screens once
set_address(ADDR_3C)
initialize()
clear_oled()
set_address(ADDR_3D)
initialize()
clear_oled()


# ============================================================
#  Adjustable settings
# ============================================================
STILL_MS = 3000         # how long phase 1 lasts (ms)
DEAD = 70               # dead zone: closer than this to the centre counts as "no move"
                        #   (set it the same as JOY_DEAD in the game)
FLIP_Y = 1              # 1 = draw the Y reading mirrored, because the GamePad we
                        #   used reports Y upside down (push up -> bigger number).
                        #   Set 0 if your pad is not inverted; the cross then
                        #   follows the hand without help.


# ============================================================
#  Variables used for the statistics
# ============================================================
X_MIN = 1023            # smallest value pushed out
X_MAX = 0               # largest value pushed out
Y_MIN = 1023
Y_MAX = 0

SUM_X = 0               # phase 1 running sum (used for the average)
SUM_Y = 0
N = 0                   # how many readings phase 1 has summed

rest_x = 512            # measured centre (only valid after phase 1 ends)
rest_y = 512

frozen = 0              # 1 = frozen, statistics stop updating so the numbers are easy to copy
last_key = 0
next_print = 0
t_begin = running_time()   # boot time, used for the phase 1 countdown


def phase():
    """Which phase we are in: 1 = keep still, 2 = push a full circle."""
    if running_time() - t_begin < STILL_MS:
        return 1
    return 2


# ============================================================
#  Draw the main screen (graphic cursor)
# ============================================================

def wipe():
    """Clear the screen buffer completely (screen[0] is always 0x40, leave it alone)."""
    i = 1
    while i < 513:
        screen[i] = 0
        i = i + 1


def put(x, y):
    """Light one pixel. Anything outside the screen is ignored."""
    if x < 0 or x > 127 or y < 0 or y > 31:
        return
    row = y >> 3
    bit = 1 << (y & 7)
    k = 1 + row * 128 + x
    screen[k] = screen[k] | bit


def hline(x0, x1, y):
    x = x0
    while x <= x1:
        put(x, y)
        x = x + 1


def vline(y0, y1, x):
    y = y0
    while y1 >= y:
        put(x, y)
        y = y + 1


def cross(x, y):
    hline(x - 2, x + 2, y)
    vline(y - 2, y + 2, x)


def mp(v, hi):
    """Map a 0~1023 reading onto 0~hi screen coordinates."""
    return v * hi // 1023


def map_y(v):
    """Map a Y reading onto a screen row, honouring FLIP_Y."""
    r = mp(v, 31)
    if FLIP_Y:
        return 31 - r
    return r


def dir_name(dx, dy):
    """Judge the direction from the offset: UP / RIGHT / DOWN / LEFT / CENTER.

       FLIP_Y is applied here and on the cursor, so the name always matches
       the way the cross moves on the screen."""
    if FLIP_Y:
        dy = -dy
    if abs(dx) < DEAD and abs(dy) < DEAD:
        return 'CENTER'
    if abs(dx) > abs(dy):
        if dx > 0:
            return 'RIGHT'
        return 'LEFT'
    if dy > 0:
        return 'DOWN'
    return 'UP'


def draw_main(cx, cy, dx, dy):
    set_address(ADDR_3C)
    wipe()

    # screen border
    hline(0, 127, 0)
    hline(0, 127, 31)
    vline(0, 31, 0)
    vline(0, 31, 127)

    # the range you pushed out (drawn as a box)
    if X_MAX > X_MIN + 4 and Y_MAX > Y_MIN + 4:
        rx0 = mp(X_MIN, 127)
        rx1 = mp(X_MAX, 127)
        ry0 = map_y(Y_MAX)
        ry1 = map_y(Y_MIN)
        hline(rx0, rx1, ry0)
        hline(rx0, rx1, ry1)
        vline(ry0, ry1, rx0)
        vline(ry0, ry1, rx1)

    # theoretical midpoint (512,512): four isolated dots, so it is not confused with the cursor cross
    put(63, 16)
    put(65, 16)
    put(64, 15)
    put(64, 17)

    # current position: cross cursor
    cross(mp(cx, 127), map_y(cy))

    # bottom line shows the direction (same flip as the cursor)
    add_text(0, 3, 'PUSH: ' + dir_name(dx, dy), 0)

    draw_screen()


# ============================================================
#  Draw the sub-screen (numbers)
# ============================================================

def fit(s):
    """One sub-screen line holds at most 12 characters; cut anything longer."""
    return s[:12]


def n4(v):
    """Pad a number to 4 digits, e.g. 7 -> "0007", so the digits do not jump."""
    s = str(v)
    while len(s) < 4:
        s = '0' + s
    return s


def draw_sub(l0, l1, l2, l3):
    set_address(ADDR_3D)
    wipe()
    add_text(0, 0, fit(l0), 0)
    add_text(0, 1, fit(l1), 0)
    add_text(0, 2, fit(l2), 0)
    add_text(0, 3, fit(l3), 0)
    draw_screen()


# ============================================================
#  Boot messages
# ============================================================
print('=== Stick calibration ===')
print('Step 1: hand off, do not touch, wait 3 s')
print('Step 2: slowly push one full circle')
print('DOWN freeze/resume, UP re-measure')


# ============================================================
#  Main loop
# ============================================================
while True:
    x = JOY_X.read_analog()
    y = JOY_Y.read_analog()
    now = running_time()
    ph = phase()

    if not frozen:
        if ph == 1:
            # Phase 1: hand still, keep summing for the average -- that is the centre
            SUM_X = SUM_X + x
            SUM_Y = SUM_Y + y
            N = N + 1
            rest_x = SUM_X // N
            rest_y = SUM_Y // N
        else:
            # Phase 2: push one full circle and record the range
            if x < X_MIN:
                X_MIN = x
            if x > X_MAX:
                X_MAX = x
            if y < Y_MIN:
                Y_MIN = y
            if y > Y_MAX:
                Y_MAX = y

    dx = x - rest_x
    dy = y - rest_y

    # ---- read the keys (simple debounce: at least 300 ms apart) ----
    d = -1
    if KEY_UP.read_digital() == 0:
        d = 0
    elif KEY_DOWN.read_digital() == 0:
        d = 1

    if d >= 0 and now - last_key > 300:
        last_key = now
        if d == 0:
            # UP key: measure everything again (the centre too)
            X_MIN = 1023
            X_MAX = 0
            Y_MIN = 1023
            Y_MAX = 0
            SUM_X = 0
            SUM_Y = 0
            N = 0
            rest_x = 512
            rest_y = 512
            frozen = 0
            t_begin = now
            print('--- reset, starting over ---')
        elif phase() == 2:
            # DOWN key: freeze / resume (phase 2 only, when there is data)
            frozen = not frozen
            if frozen:
                print('--- results (write these down) ---')
                print('rest X =', rest_x, '  rest Y =', rest_y)
                print('X range', X_MIN, '~', X_MAX)
                print('Y range', Y_MIN, '~', Y_MAX)
                print('Fill back into the game:')
                print('  JOY_XC =', rest_x)
                print('  JOY_YC =', rest_y)
        else:
            print('--- not yet: let the stick rest for a moment ---')

    # ---- draw ----
    draw_main(x, y, dx, dy)

    if frozen:
        draw_sub('X-CTR ' + str(rest_x),
                 'Y-CTR ' + str(rest_y),
                 'X ' + n4(X_MIN) + '-' + n4(X_MAX),
                 'Y ' + n4(Y_MIN) + '-' + n4(Y_MAX))
    elif ph == 1:
        draw_sub('1 KEEP STILL',
                 'WAIT ' + str((STILL_MS - (now - t_begin) + 999) // 1000),
                 'X CUR ' + str(x),
                 'Y CUR ' + str(y))
    else:
        draw_sub('2 PUSH ROUND',
                 'MID ' + str(rest_x) + ' ' + str(rest_y),
                 'X ' + n4(X_MIN) + '-' + n4(X_MAX),
                 'Y ' + n4(Y_MIN) + '-' + n4(Y_MAX))

    # Print a line to serial now and then, handy for history in Mu
    if not frozen and ph == 2 and now >= next_print:
        next_print = now + 250
        print(x, y)

    sleep(40)
