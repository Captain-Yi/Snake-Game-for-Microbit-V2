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
#  Snake — the one and only "read-and-edit" version
# ============================================================
# [Make ALL changes in this file]
#   Save, then run once from the project root:
#       python3 build.py
#   It builds the two flash versions (red bit / green bit), then you upload them.
#
# [Why two flash versions]
#   The two boards' stick rest values differ (red 493/523, green 529/530),
#   so mixing them makes "the snake run by itself". The table is at the top of build.py.
#
# [Upload 3 files]
#   main.py + ssd1306.py + ssd1306_text.py
#   (the last two are the teacher's display drivers, do not change them)
#
# ============================================================
#  This file is 11 big blocks top to bottom (beginners: read straight down)
# ============================================================
#    1. import        ready-made tools we use (pins, display driver, random)
#    2. Constants     every "change it if you like" number: speed, colour, volume, limit...
#    3. Snake state   body coords, score, food position — what changes while playing
#    4. Game rules    how the snake moves, how eating / crashing is decided, how food spawns
#    5. Drawing       draw snake and food to the main screen (write into the frame buffer)
#    6. LED/vibration/sound   three feedback parts (all "non-blocking", see below)
#    7. Radio         wireless module for two-player mode (loaded only when used, saves RAM)
#    8. Reading input how the buttons and stick are read
#    9. Screens       what each screen looks like: menu / difficulty / result screen
#   10. Boot          set pins, turn on screens, set every variable's starting value
#   11. Main loop     while True runs each stage by the state machine (core of the program!)
#
# ============================================================
#  Three key ideas for beginners (read this before the main loop)
# ============================================================
#  · State machine: at any moment the whole game is in exactly one "state"
#    (0=boot screen 6=difficulty 1=countdown 2=playing 5=pause 3=result screen 4=two-player).
#    Variable st holds the current state; each loop pass looks at st, takes that branch.
#  · Non-blocking: nowhere is there a sleep(3000) style "freeze and wait".
#    Anything "to do in a while" just records a target moment (e.g. next_step = now + 300);
#    every loop pass checks "is it time yet?" and only then acts. The gain: while waiting,
#    buttons, screen updates and blinking LEDs keep responding as usual.
#  · Saving memory: the micro:bit has very little RAM and storage, so:
#    import a module only when used, keep coords in a bytearray not a list,
#    and redraw the whole screen each frame instead of keeping a second copy. See the notes.
# ============================================================
#  How to play
# ============================================================
#   First screen: up = single player, left = two-player (radio) mode
#                 side screen: how to play (stick / eat to grow / 1-min two-player limit)
#   Single player 2nd screen: up=slow right=medium down=fast, left goes back
#                 side screen teaches pause/resume: hold up 1 s to pause,
#                 while paused up=resume, down=quit
#   Countdown     press left during 3-2-1 to cancel and re-pick difficulty (not two-player)
#   Playing       the stick sets direction (the buttons do nothing)
#                 single player is endless, no time limit; two-player is 60 s
#   Two-player    both boards press left, then each presses down to confirm; both start
#                 when time is up / after a crash scores swap and it shows YOU WIN / YOU LOSE
#                 while waiting the side screen shows PLEASE WAIT + seconds left;
#                 press down (WAIT_QUIT) to give up and go straight back to the menu
#   Pause         hold up for 1 second (no pause in two-player, the timers would drift apart)
#   Result        press any direction button to go back to the first screen
#
# Feedback (all three fire together when you eat):
#   RGB LED   eat=teal-green flash  crash=steady amber  time up=steady sky blue
#   Vibration eat=a gentle buzz  crash=a long buzz
#   Buzzer    eat=high tone  crash=low tone  countdown=one beep per number
#   Boot      a short rising arpeggio C5→C6 (~1.2 s, background, does not block boot screen)
#
# LED matrix (the little 5x5 grid on the board):
#   countdown 3/2/1   pause two bars   crash X   time up hourglass
#   two-player win happy face  lose sad face (official HAPPY/SAD patterns)  off while playing
#
# ============================================================
#  Emergency switches if memory runs out (MemoryError) (below, in the constants)
# ============================================================
#   USE_MATRIX = 1   → set to 0 (do not load the LED matrix module)
#   SOUND      = 1   → set to 0 (do not load the sound module)
#
# ============================================================

# ---- Block 1: imports, the ready-made tools we use ----
# Everything is already wired on the GamePad board; the pins are:
#   pin0 / pin1      = stick X / Y (analog read 0~1023)
#   pin5/11/13/15    = the four direction buttons (digital: pressed=0, released=1)
#   pin8             = vibration motor (write 1 to buzz, 0 to stop)
#   pin9 / 14 / 16   = RGB LED red / green / blue (analog write sets brightness)
#   pin12            = the buzzer on the GamePad (all sound comes out here)
from microbit import running_time    # ms since power-on; all timing is based on it
from microbit import pin0, pin1, pin5, pin8, pin9, pin11,\
    pin12, pin13, pin14, pin15, pin16
# Driver functions for the two OLED screens (from the teacher's ssd1306.py):
#   S           = the 513-byte frame buffer: write here, then push the block to the screen
#   set_address = pick which screen is next (the two have different I2C addresses)
#   ADDR_3C     = main screen (left, game); ADDR_3D = side screen (right, text)
#   initialize / clear_oled = turn the screens on, clear them
from ssd1306 import (screen as S, set_address, draw_screen,
                     ADDR_3C, ADDR_3D, initialize, clear_oled)
from ssd1306_text import add_text   # write one line of small 5x5 text on screen
import random                       # random numbers (for spawning food at random)


# ============================================================
#  Block 2: constants (every number that never changes at run time; tweak here)
# ============================================================
# The game treats the main screen as a grid board: the screen is 128x32 pixels,
# each cell is 4 px wide and 2 px high, so the board is 32 columns x 16 rows.
# Snake and food use logical coords (column/row); drawing converts them to pixels.
COLS = 32          # board columns: 128 px wide / 4 px per cell
ROWS = 16          # board rows: 32 px high / 2 px per cell
MAX_LEN = 64       # max snake length (size of the coord array; 64 is plenty)

# Directions are the numbers 0~3 (cheaper than "up/right" strings, easy to compare).
# DX/DY are the matching "coordinate step tables": e.g. with dir=RIGHT(=1),
# next cell = current cell + (DX[1], DY[1]) = one step right.
# Note screen y grows downwards, so "up" is dy = -1.
UP, RIGHT, DOWN, LEFT = 0, 1, 2, 3
DX = (0, 1, 0, -1)          # x step for each direction
DY = (-1, 0, 1, 0)          # y step for each direction

# Three difficulties: (start speed, top speed), in "ms per step"
# (smaller is faster; slow/medium start and cap were both tuned up from the first version)
SPEED = ((380, 210), (280, 170), (240, 150))

# Two-player speed: fixed medium pace, but a slightly faster start than single-player medium,
# same top speed as medium. Both sides use the same numbers, so it is fair.
SPEED_2P = (270, 180)

# ============================================================
#  Joystick calibration
# ============================================================
#  Each axis of the stick reports 0-1023. With the stick released the
#  reading is its *rest* value (the centre). 512 is the middle of the
#  range, but every stick is a little different, so the centre is a
#  setting rather than a fact.
#
#  Direction is decided by (reading - centre): an offset larger than
#  the dead zone counts as a push.
#
#  To calibrate a particular board, run tools/calibrate on it and save
#  the numbers it prints into calib.py next to this file:
#
#      XC   = 497     # rest reading, X axis
#      YC   = 523     # rest reading, Y axis
#      DEAD = 70      # dead zone: ignore offsets smaller than this
#      XF   = 0       # 1 = reverse the X axis
#      YF   = 1       # 1 = reverse the Y axis (some pads are inverted)
#
#  calib.py is optional. Without it the defaults below are used.
JOY_XC = 512
JOY_YC = 512
JOY_DEAD = 70
JOY_XF = 0
JOY_YF = 0

try:
    import calib            # optional per-board calibration
    JOY_XC = calib.XC
    JOY_YC = calib.YC
    JOY_DEAD = calib.DEAD
    JOY_XF = calib.XF
    JOY_YF = calib.YF
except (ImportError, AttributeError):
    pass                    # no calib.py: keep the defaults

# ---- Scoring and combo ----
# Eating scores. The combo is a "time window": after eating one (at this run's difficulty),
# eating the next within COMBO_MS ms counts as a combo (each bite renews the window);
# reaching COMBO_NEED bites pays a bonus and speeds up one step (COMBO_UP ms quicker each,
# never breaking the cap in SPEED).
# [Why it cannot break on "one step without eating"] Food spawns at random, so crawling
# to the next always takes a dozen-plus steps; per-step breaks would keep the combo at 1.
FOOD_SCORE = 5              # points per bite
COMBO_NEED = 5              # bites in a row for one bonus
COMBO_BONUS = 20            # bonus points
COMBO_UP = 15               # ms faster per combo
# The combo window depends on difficulty: slow moves slowly (380 ms/step), reaching the
# next food takes 20-plus steps on average, so 10 s is too tight and it is stretched to 14 s;
# medium/fast are comfortable at 10 s, so they stay. Two-player uses the LINK_LV entry.
COMBO_MS = (14000, 10000, 10000)

# ---- Which pin each feedback part uses (the GamePad is pre-wired) ----
PIN_VIB = pin8              # vibration motor: write 1 to buzz
PIN_R = pin9                # red LED
PIN_G = pin14               # green LED
PIN_B = pin16               # blue LED
PIN_AUDIO = pin12           # buzzer on the GamePad. Every sound function names this pin,
                            #   so the GamePad buzzer is the only output, not the on-board one
SOUND = 1                   # set to 0 if memory is short (turning sound off saves a little)

# ---- RGB LED brightness and colour for each event ----
# RGB_BRIGHT is the overall brightness cap: 0-1023, smaller = dimmer.
# This LED is wired "common anode": write 0 for brightest, 1023 for off,
# so dimming uses an "inverted" PWM duty cycle (see the _led comment below).
# The default 120 is fairly soft; for dimmer go lower (e.g. 80),
# for brighter go higher (e.g. 250).
RGB_BRIGHT = 120

# Colour for each event. Each colour is (R, G, B) as 0-100 percent.
# We avoid pure colours such as red (100,0,0) or green (0,100,0): their
# brightness concentrates and looks harsh; mixing another colour is softer.
C_EAT  = (30, 100, 55)      # ate food: soft teal-green (a touch of blue)
C_DIE  = (100, 35, 10)      # crashed: soft amber-orange (green, not pure red)
C_TIME = (30, 70, 100)      # time up: soft sky blue (a touch of green)
C_PAUSE = (35, 45, 100)     # pause: soft blue-violet (the GamePad RGB LED)
C_OFF  = (0, 0, 0)          # off

# ---- LED matrix patterns (what the 5x5 display on the micro:bit shows) ----
# Each pattern is 5 rows of 5 digits; rows are separated by colons.
# Digit 9 = brightest, 0 = off (between = medium; only 0 and 9 used here).
# To change a pattern, draw your own "pixel art" in this format.
DIGIT_3 = '99999:00009:99999:00009:99999'   # 3 (full-width middle bar, like 2)
DIGIT_2 = '99999:00009:99999:90000:99999'   # 2 (differs from 3 on row 4)
DIGIT_1 = '00900:09900:00900:00900:09990'   # 1
ICON_PAUSE = '00000:99099:99099:99099:00000'   # the pause button's two bars
ICON_DEAD = '90009:09090:00900:09090:90009'   # a cross
ICON_TIME = '99999:09990:00900:09990:99999'   # hourglass (time has run out)
# Win/lose faces for two-player, copied from the official micro:bit HAPPY/SAD.
# [Pitfall] Image('HAPPY'), building an image by name, is not supported on
# the board (it raises ValueError: unexpected character in Image definition --
#  that was the crash at the end of every two-player match); pass the string.
ICON_WIN = '00000:09090:00000:90009:09990'   # official HAPPY: upturned smile
ICON_LOSE = '00000:09090:00000:09990:90009'  # official SAD: downturned mouth

# ---- Timing of pause / result screen / time limit ----
# Pause: the up button must be held this long to count (milliseconds).
# Too short and a turn while playing can trigger pause by accident.
PAUSE_HOLD_MS = 1000

# Whether to use the LED matrix (the 5x5 display on the micro:bit).
# It loads an extra module and costs a little memory.
# If flashing reports MemoryError, set this to 0 first.
USE_MATRIX = 1

# The result screen must stay this long before it accepts a key (ms).
# Your hand is often still on a key at the crash, so it would flash past.
OVER_HOLD_MS = 500

LIMIT = 0                   # single-player limit in seconds (0 = endless mode)
LIMIT_2P = 60               # two-player limit in seconds (both sides must match)
COUNT_MS = 700              # how long each digit of the opening 3-2-1 stays

# ---- Timing of two-player (radio) mode ----
# There is no "server": both boards are peers and broadcast over radio.
# Radio can't guarantee one send = one arrival, so key messages are re-sent.
RG = 7                      # radio channel (must match; a shared one crosstalks)
LINK_LV = 1                 # fixed two-player difficulty (0 slow, 1 mid, 2 fast)
HELLO_MS = 400              # how often the handshake ack packet is re-sent
LINK_WAIT = 15000           # how long to wait for the peer's ack before giving up
RESEND_MS = 600             # how often to re-send your own score after the round
WAIT_R = 15000              # default wait window (show_over overrides per case)
WAIT_OVER_MS = 5000         # after a shared time-up, how long to wait for a score
RESEND_MORE = 5             # after receiving their score, broadcast this many more
                            #   (without these, the later loser misses the score)
WAIT_QUIT = DOWN            # while waiting, this key gives up and returns to menu
WAIT_DSP_MS = 500           # how often the wait screen refreshes (seconds left)

# ---- Two refresh rates during play ----
BLINK_MS = 250              # how often the food blinks (milliseconds)
STATUS_MS = 200             # how often the secondary screen's score/time refreshes


# ============================================================
#  Block 3: the snake's state (values that change during a round)
# ============================================================
# [How the body is stored -- ring queue; beginners, read this part closely]
# The snake is a run of cells, but we don't add/remove on a list (micro:bit has
# little memory, slow appends); two fixed arrays bx/by hold the body in order.
# head / tail are indices: head is the head cell, tail is the tail cell.
#
# One step = write the cell ahead of the head (head+1), erase the tail (tail+1);
# an index past the end wraps to 0 (% MAX_LEN), like a closed ring,
# hence "ring queue". Diagram (the array stays that size; the snake circles):
#
#    index:  0     1     2     3     4     5     6
#          [tail] [body] [body] [head]  .     .     .
#           ↑tail              ↑head
#    next: head→5 writes the new head; tail→1 frees the old tail (length same)
#
# On a food step only head advances, not tail, so the snake grows one cell;
# length is the cell count; drawing/collision walks from tail to head.
bx = bytearray(MAX_LEN)     # x of each cell (bytearray = fixed small array)
by = bytearray(MAX_LEN)     # y of each cell
head = 0                    # where the head sits in the array (index)
tail = 0                    # where the tail sits in the array (index)
length = 3                  # cells in the snake now (3 at the start)
dir = RIGHT                 # direction now (0 up, 1 right, 2 down, 3 left)
last_moved = RIGHT          # last real move direction (the U-turn check uses it)
score = 0                   # current score
combo = 0                   # combo count (a reward at COMBO_NEED)
combo_dead = 0              # when the combo expires (0 = no combo now)
combo_ms = 10000            # combo window this round (from COMBO_MS, by difficulty)
food_x = 0                  # which cell the food is in (column)
food_y = 0                  # which cell the food is in (row)

step_ms = 300               # current speed: ms per step (smaller = faster)
_min_ms = 150               # fastest speed allowed (combo floor, set by difficulty)

# The main screen keeps no separate buffer: redraw the whole board each time.
# The S buffer in the screen module is shared by both screens, so writing on
# the secondary screen clobbers it; redrawing makes that harmless and saves 513 bytes.


# ============================================================
#  Block 4: game rules (how the snake moves, eats and dies)
# ============================================================

def on_snake(x, y):
    """Check whether the cell (x, y) is occupied by the snake body.

       Method: walk from the tail index along the array to the head index;
       any cell whose coordinates equal (x, y) gives True.
       Used before placing food so it never lands on the snake;
       the self-collision check uses it too (see step())."""
    i = tail                       # start at the tail
    while True:
        if bx[i] == x and by[i] == y:
            return True            # a cell is exactly here -> body
        if i == head:
            return False           # no match up to the head -> not body
        i = (i + 1) % MAX_LEN      # index +1, wrapping to 0 at the end (ring queue)


def new_food():
    """Pick an empty cell and put the new food there.

       Rule 1: never the outer ring -- eating at the edge means crashing.
       Rule 2: never on the snake body (checked with on_snake).
       Method: try 20 random cells first (usually a few tries, very cheap);
       if the snake nearly fills the board and all 20 fail, scan honestly
       cell by cell from the top for the first empty one -- guaranteed to fit."""
    global food_x, food_y
    n = 0
    while n < 20:
        x = random.randint(1, COLS - 2)     # only 1 ~ COLS-2 (skip the outer ring)
        y = random.randint(1, ROWS - 2)
        if not on_snake(x, y):
            food_x = x
            food_y = y
            return
        n = n + 1
    # 20 random tries failed (the snake nearly fills the board), so scan cell by cell
    y = 1
    while y < ROWS - 1:
        x = 1
        while x < COLS - 1:
            if not on_snake(x, y):
                food_x = x
                food_y = y
                return
            x = x + 1
        y = y + 1


def reset():
    """Set up a fresh board (called on every start or restart).

       The snake starts as three horizontal cells at the board centre, head
       facing right. As a ring queue: slots [0][1][2] hold the snake,
       tail=0 (tail) head=2 (head). Score and combo are cleared,
       then one new food is placed."""
    global head, tail, length, dir, score, combo, combo_dead, last_moved
    cx = COLS // 2                 # centre column of the board
    cy = ROWS // 2                 # centre row of the board
    length = 3                     # three cells at the start
    head = 2                       # head in slot 2 of the array
    tail = 0                       # tail in slot 0 of the array
    bx[0] = cx - 2                 # three in a row: tail on the left...
    bx[1] = cx - 1
    bx[2] = cx                     # ...head on the right
    by[0] = cy                     # all three on the same row
    by[1] = cy
    by[2] = cy
    dir = RIGHT                    # move right (away from the tail)
    last_moved = RIGHT             # the U-turn baseline also resets to right
    score = 0                      # score cleared
    combo = 0                      # combo cleared
    combo_dead = 0                 # combo expiry cleared too
    new_food()                     # place the first food


def turn(d):
    """Change the snake's direction (d is the new direction, 0~3).

       Rule: no U-turns. The check for "U-turn" looks at the direction actually
       taken last step (last_moved), not at dir — because the snake only moves
       every 100–200 ms, and by then the loop has spun dozens of times, so the
       player can flick the stick several times: moving right, a quick "up→left",
       the second left turn would pass if only dir were compared, and the snake
       would step 180° into its own body (a baffling death). last_moved is the
       gate: one step accepts only the first turn; wait until the snake really moves."""
    global dir
    if (d + 2) % 4 == last_moved:  # 0/2 and 1/3 are opposite: +2 then %4 gives the reverse
        return
    dir = d


def step():
    """The snake takes one step. All the core rules of the game live here.

       The return value tells the main loop what happened:
         0 = a normal step
         1 = food eaten (main loop lights a lamp / vibrates / beeps)
         2 = dead (wall or itself; main loop goes to the result screen)
         3 = this bite filled the combo → bonus paid (main loop reacts big)
    """
    global head, tail, length, score, combo, combo_dead, step_ms, _min_ms
    global last_moved

    # First work out which cell the new head lands on if we keep this direction
    nx = bx[head] + DX[dir]
    ny = by[head] + DY[dir]

    # 1) Off the screen edge = dead (no wall is drawn, but the edge still kills)
    if nx < 0 or nx >= COLS or ny < 0 or ny >= ROWS:
        return 2

    # 2) Hitting itself: does the new head cell already hold part of the body?
    grow = (nx == food_x and ny == food_y)   # new head on the food = grow this step
    i = tail
    while True:
        # Detail: if it does not eat, the tail moves away this step (tail+1),
        # so "new head hits the old tail tip" is not death; only a real bite
        # or a hit on some other body part counts as death.
        if grow or i != tail:
            if bx[i] == nx and by[i] == ny:
                return 2
        if i == head:
            break
        i = (i + 1) % MAX_LEN

    # 3) Move: write the new head into the next array slot (head+1, ring wrap)
    nh = (head + 1) % MAX_LEN
    bx[nh] = nx
    by[nh] = ny
    head = nh
    last_moved = dir       # step really taken: U-turns now use this direction

    # 4) Eat = grow; otherwise the tail shifts one cell (total length stays)
    if grow:
        length = length + 1         # head grows, tail stays = longer
        score = score + FOOD_SCORE
        # Combo check: last bite still inside its window → this one counts on;
        # expired / this is the first bite → start counting again from 1.
        t = running_time()
        if combo_dead and t < combo_dead:
            combo = combo + 1
        else:
            combo = 1
        combo_dead = t + combo_ms   # each bite pushes the window on (by difficulty)
        # Enough in a row: pay bonus, reset combo, speed up one notch (capped)
        if combo >= COMBO_NEED:
            combo = 0
            combo_dead = 0
            score = score + COMBO_BONUS
            if step_ms > _min_ms:
                step_ms = step_ms - COMBO_UP
                if step_ms < _min_ms:
                    step_ms = _min_ms
            if length < MAX_LEN:
                new_food()          # board not full yet → drop another food
            return 3                # this bite fired the combo bonus (big feedback)
        if length < MAX_LEN:
            new_food()              # board not full yet → drop another food
        return 1

    # No food this step: the combo is not reset (the window above expires it),
    # and the tail just moves one cell as usual
    tail = (tail + 1) % MAX_LEN     # tail moves one cell (old tail cell is freed)
    return 0


# ============================================================
#  Block 5: drawing (paint the snake and the food on the main screen)
# ============================================================
# [How the screen frame buffer works — the minimum a beginner needs]
# The display driver keeps a 513-byte "frame buffer" S in memory:
#   S[0] is a fixed command byte (0x40); only S[1]~S[512] carry the picture.
# These 512 bytes map to 128x32 pixels: each "byte row" of 128 bytes covers
# 8 rows, 4 byte rows total; a byte's 8 bits (bit0~bit7) map to 8 rows top-down.
# To light a pixel = set the matching bit in the matching byte (bitwise OR),
# to clear it = clear that bit to 0 (bitwise AND).
# After writing, call draw_screen() to push the whole buffer at once; then it shows.

def cell(gx, gy, on):
    """Light (on=1) or clear (on=0) cell at column gx, row gy of the board.

       The conversion (all bitwise — go through it slowly):
         one cell = 4 pixels wide x 2 pixels tall.
         y = gy*2        pixel row of the cell's top edge (each cell is 2 dots tall)
         row = y >> 3    which byte row that pixel falls in (>>3 is //8)
         bit = y & 7     which bit inside the byte (%8; only ever 0/2/4/6)
         mask            light both bits at once, so the mask is two adjacent 1s
         base            index of the first of this cell's 4 bytes (+1 skips cmd byte)
    """
    y = gy * 2                    # top line of this cell sits on which dot
    row = y >> 3                  # which byte row (0~3)
    bit = y & 7                   # bit inside the byte (only 0/2/4/6)
    mask = (1 << bit) | (1 << (bit + 1))   # a cell is 2 dots tall
    base = 1 + row * 128 + gx * 4
    k = 0
    while k < 4:
        if on:
            S[base + k] = S[base + k] | mask        # bitwise OR = set both bits to 1
        else:
            S[base + k] = S[base + k] & (255 ^ mask)  # invert then AND = clear both bits
        k = k + 1


def draw_board():
    """Redraw the whole board: clear the buffer → snake → food → border.

       The approach is "redraw the whole thing each step", not paint a new head
       and erase the old tail. Good: no second "previous frame" buffer to keep
       (saves 513 bytes, precious on a micro:bit); bad: a few ms more per step,
       but the slowest level is still 150 ms a step, so there is plenty of time."""
    i = 1
    while i < 513:                # 1) clear the buffer (S[0] is the command byte, leave it)
        S[i] = 0
        i = i + 1
    k = tail                      # 2) draw from the tail along the ring to the head
    while True:
        cell(bx[k], by[k], 1)
        if k == head:
            break
        k = (k + 1) % MAX_LEN
    if food_on:                   # 3) draw food (food_on=False: skipped = blink)
        cell(food_x, food_y, 1)
    border()                      # 4) draw the border last (it sits on top)


def push():
    """Push the finished main-screen buffer to the left screen (0x3C) in one go.

       cell()/draw_board() above only change S in memory;
       only this call actually changes what the screen shows."""
    set_address(ADDR_3C)
    draw_screen()


def border():
    """Draw a 1-pixel border around the edge, hinting "off the edge = death".

       Set the top/bottom/left/right pixels directly in the frame buffer S.
       Every frame is redrawn whole, so the border is redrawn too and stays on top."""
    i = 0
    while i < 128:
        S[1 + i] = S[1 + i] | 1                # bit0 = top line
        S[1 + 384 + i] = S[1 + 384 + i] | 128  # bit7 = bottom line
        i = i + 1
    py = 0
    while py < 32:
        row = py >> 3
        bit = 1 << (py & 7)
        S[1 + row * 128] = S[1 + row * 128] | bit
        S[1 + row * 128 + 127] = S[1 + row * 128 + 127] | bit
        py = py + 1





def fit(s):
    """The sub-screen fits at most 12 chars per line (5x5 font x 12 = its width),
       anything longer gets its tail cut off so nothing is written off-screen."""
    if len(s) > 12:
        return s[:12]
    return s


def panel(addr, a, b, c, d):
    """Write 4 lines of text to one screen (a layout helper for the secondary screen).

       addr = screen address (use ADDR_3D); a~d = the four text lines ('' = blank row).
       Each line is auto-centred. How: clear the frame buffer → add_text each line
       (the last arg of add_text is 0 = write the frame buffer only, don't push yet) →
       one final draw_screen() pushes the whole block at once: fast and no flicker."""
    set_address(addr)
    i = 1
    while i < 513:                 # clear frame buffer (S[0] = command byte, leave it)
        S[i] = 0
        i = i + 1
    row = 0
    for t in (a, b, c, d):
        t = fit(t)
        add_text((12 - len(t)) // 2, row, t, 0)   # ((12-len)//2) = centring start column
        row = row + 1
    draw_screen()


def overlay(t):
    """Draw one line of text over the board on the main screen (the board stays visible).

       Use: PAUSED when paused, 3/2/1 in the countdown, GAME OVER on the result screen.
       The frame buffer S is shared by both screens and may still hold the secondary
       screen's content, so redraw the whole board first, write the text, then push."""
    draw_board()
    t = fit(t)
    add_text((12 - len(t)) // 2, 1, t, 0)   # fixed on row 1
    push()


def nn(v):
    """Turn a number into at least two digits, e.g. 7 → "07".

       Purely for looks: the seconds/score fields on the secondary screen have a fixed
       width, so the digits don't jitter left and right as the ones column changes."""
    s = str(v)
    if len(s) < 2:
        return '0' + s
    return s


# ============================================================
#  Block 6: LEDs / vibration / sound (three "non-blocking" feedbacks)
# ============================================================
# [What "non-blocking" means, and why the whole program is written this way]
# To make an LED "on for 300 ms, then off", the naive way is on → sleep(300) → off.
# But during sleep the whole program freezes, and even the buttons stop responding.
# Our way: when the LED turns on, record "the time it should go off" in _rgb_end,
# and the main loop calls tick() each pass to check "is it due?"; only then switch off.
# The LED blinks while the game runs as usual — that is what non-blocking means.
# Vibration (_vib_end) and sound (beep doesn't wait itself) work the same way.
_vib_end = 0     # time when vibration should stop (0 = not vibrating)
_rgb_end = 0     # time when the RGB LED should go off (0 = not flashing)
_MUS = None      # cache for the music module (import on first use, saves memory)
_DISP = None     # cache for the LED matrix display object (same reason)


def _led(p, v):
    """Light one RGB LED channel (p is the pin) at percentage v (0~100).

       This LED is "common-anode" wired: writing 0 is brightest, writing 1023 is off.
       So brightness can't just be 0/1; use the PWM duty "inverted":
           full on → write_analog(1023 - RGB_BRIGHT)
           off     → write_analog(1023)
       Actual brightness = RGB_BRIGHT x (v / 100); master switch and colours combine.
       (Names starting with _ are internal functions; don't call this from other code.)"""
    if v > 0:
        d = 1023 - RGB_BRIGHT * v // 100   # percentage → the inverted duty value
        if d < 0:
            d = 0
        p.write_analog(d)
    else:
        p.write_analog(1023)               # write 1023 = this channel fully off


def rgb(col):
    """Keep the RGB LED on one colour until rgb() is called again.

       col is (red, green, blue) percentages, taken straight from the constants
       C_EAT / C_DIE / C_TIME / C_PAUSE / C_OFF.
       Used where the light must stay on as a reminder, e.g. crash / time up."""
    global _rgb_end
    _rgb_end = 0            # clear the "flash then off" timer (steady on wins)
    _led(PIN_R, col[0])
    _led(PIN_G, col[1])
    _led(PIN_B, col[2])


def flash_rgb(col, ms):
    """Light the RGB LED for ms ms, then let it turn itself off (used when eating).

       The "turn off after" part doesn't wait here (no sleep); it just records
       _rgb_end for tick() in the main loop to switch off when due — non-blocking."""
    global _rgb_end
    _led(PIN_R, col[0])
    _led(PIN_G, col[1])
    _led(PIN_B, col[2])
    _rgb_end = running_time() + ms


def matrix(img):
    """Show a pattern on the 5x5 LED matrix on the micro:bit board itself.

       img is DIGIT_3 / ICON_PAUSE etc. from the constants; pass None to clear the matrix
       (e.g. keep it dark during play so it doesn't glare).
       With USE_MATRIX = 0 the function returns at once, the matrix stays dead,
       and the display module is never loaded — an escape hatch for low memory."""
    if not USE_MATRIX:
        return
    global _DISP
    if _DISP is None:                  # import display only on first use
        if USE_MATRIX:
            from microbit import display
            _DISP = display
        else:
            return
    if img is None:
        _DISP.clear()                  # clear the whole matrix
    else:
        from microbit import Image
        _DISP.show(Image(img))         # only takes a matrix string Image('99999:...')


def pulse(ms):
    """Vibrate the motor for ms ms; tick() shuts it off when due (non-blocking)."""
    global _vib_end
    PIN_VIB.write_digital(1)           # write 1 = motor starts spinning
    _vib_end = running_time() + ms


def tick():
    """The "alarm clock" the main loop calls each pass: kill vibration / flash when due.

       It costs almost nothing itself (just compares times), but with it
       everything else can safely "turn things on and forget the cleanup"."""
    global _vib_end, _rgb_end
    t = running_time()
    if _vib_end and t >= _vib_end:     # vibration time is up → stop
        PIN_VIB.write_digital(0)
        _vib_end = 0
    if _rgb_end and t >= _rgb_end:     # flash time is up → lights off
        rgb(C_OFF)
        _rgb_end = 0


def beep(f, ms):
    """Beep once: f = frequency (Hz, higher = shriller), ms = how long.

       pitch's wait=False means "just start the sound, don't wait for it to end" —
       non-blocking again. With SOUND=0 it returns at once, without even loading the
       music module (saves memory); import music only on first use."""
    global _MUS
    if not SOUND:
        return
    if _MUS is None:
        import music
        _MUS = music
    _MUS.pitch(f, ms, pin=PIN_AUDIO, wait=False)   # pin= = buzzer on the add-on board


def boot_music():
    """Boot jingle: C5→E5→G5→C6, a rising arpeggio, about 1.2 seconds.

       What we want is "short but memorable": four notes climbing, the last C6 held,
       so it sounds like "ding-ding-ding-dong~".
       Played in the background with music.play (wait=False), so the UI appears at once,
       music and picture arrive together, and nothing is held up.
       Note syntax 'c5:1' = middle C for 1 beat; music defaults to 120 bpm
       (one beat = 0.5 s), so we raise the tempo to 240 bpm (one beat = 0.25 s):
       the whole run is 0.25×3 + 0.5 = 1.25 s, just short enough.
       Shares the lazy _MUS load with beep(); with SOUND=0 the whole thing is skipped."""
    global _MUS
    if not SOUND:
        return
    if _MUS is None:
        import music
        _MUS = music
    _MUS.set_tempo(bpm=240)          # double the tempo, the whole run down to ~1.2 s
    _MUS.play(['c5:1', 'e5:1', 'g5:1', 'c6:2'],
              pin=PIN_AUDIO, wait=False)   # wait=False = background play, no blocking


# ============================================================
#  Block 7: radio (two-player mode only)
# ============================================================
# [Why not just import radio at the very start]
# The radio module grabs a chunk of memory on load, and solo play never needs it.
# So we use "empty shell + load on first use": RM starts as None,
# and only the first ron()/rmod() call really imports it. Solo play never pays it.
RM = None


def rmod():
    """Get the radio module (imported on first call, then cached)."""
    global RM
    if RM is None:
        import radio
        RM = radio
    return RM


def ron():
    """Power the radio on and set our channel (RG). Used to send scores in 2P."""
    r = rmod()
    r.on()
    r.config(group=RG)


def roff():
    """Power the radio off (does nothing if it was never turned on).
       In game we switch it off: saves power and memory, avoids extra noise."""
    if RM is not None:
        RM.off()


# ============================================================
#  Block 8: reading input (D-pad + stick)
# ============================================================

def key():
    """Read the four D-pad keys. Returns UP/RIGHT/DOWN/LEFT (0~3), -1 if none.

       GamePad buttons are active-low: a pressed key reads back as 0.
       Menus/pause/result use the D-pad; in game only the stick steers."""
    if pin13.read_digital() == 0:      # up pressed (0 = closed)
        return UP
    if pin11.read_digital() == 0:      # right
        return RIGHT
    if pin15.read_digital() == 0:      # down
        return DOWN
    if pin5.read_digital() == 0:       # left
        return LEFT
    return -1                          # nothing pressed


def all_idle():
    """Are all four D-pad keys released? (1 = all released, 0 = a key is held).

       Use: avoid stray presses when the screen changes - if the player came
       in holding a key, wait until all are released before taking new input."""
    if pin13.read_digital() == 0:
        return 0
    if pin11.read_digital() == 0:
        return 0
    if pin15.read_digital() == 0:
        return 0
    if pin5.read_digital() == 0:
        return 0
    return 1


def joy():
    """Read the stick and resolve it to one of four directions. -1 if not pushed.

       In game only the stick steers, not the D-pad (D-pad is for pause etc.).
       Steps (they use the calibration values in the constants block):
         1. read the analog value minus the rest value -> how far it is pushed
         2. flip an inverted axis using the invert switches
         3. X and Y offsets both inside the dead zone -> treat as idle (no jitter)
         4. the bigger offset wins (a diagonal push picks one main direction)"""
    x = pin0.read_analog() - JOY_XC    # X offset: 0 = dead centre
    y = pin1.read_analog() - JOY_YC    # Y offset
    if JOY_XF:                         # flip if this board has left/right swapped
        x = -x
    if JOY_YF:                         # flip if up/down is inverted (both boards read 1)
        y = -y
    if abs(x) < JOY_DEAD and abs(y) < JOY_DEAD:
        return -1                      # offset too small -> not pushed, ignore
    if abs(x) > abs(y):                # pushed harder sideways -> left/right
        if x > 0:
            return RIGHT
        return LEFT
    if y > 0:                          # else vertical: screen y grows downward
        return DOWN
    return UP


# ============================================================
#  Block 9: the screens (what each looks like, and when it shows)
# ============================================================
# Main screen (0x3C) on the left, second screen (0x3D) on the right.
# panel(screen, line 1, line 2, line 3, line 4) = four lines filling the screen.

def show_menu():
    """First screen at power-on (the one shown when st=0).

       Left: game name + two mode entries (UP = single, LEFT = two players).
       Right: quick controls (stick moves / eat to grow / 2P is 1 minute)."""
    panel(ADDR_3C, 'SNAKE GAME', 'UP = SINGLE', 'LEFT=2 PLAY', '')
    panel(ADDR_3D, 'HOW TO PLAY', 'JOY = MOVE', 'EAT AND GROW', '2P=1 MINUTE')


def show_single():
    """Second single screen (shown when st=6): pick difficulty + pause tutorial.

       Left: three difficulties on three keys (UP = slow, RIGHT = mid, DOWN = fast).
       Right: how to pause (hold UP for 1 second in game),
             resume = UP, quit = DOWN in pause, LEFT = back to screen one.
       Note: the player entered while holding UP, so wait here for
       all four keys to be released before taking a choice (sel_ready gate, st==6)."""
    panel(ADDR_3C, 'SINGLE MODE', 'UP = SLOW', 'RIGHT = MID', 'DOWN = FAST')
    panel(ADDR_3D, 'PAUSE=UP 1S', 'RESUME=UP', 'QUIT=DOWN', 'LEFT = BACK')


def start_game():
    """Set-up before a real game (called after the mode/difficulty is chosen).

       Four things happen:
       1. set this game's time limit from the mode (single unlimited, 2P 60 s)
       2. set this game's speed table (2P uses its own SPEED_2P)
       3. reset() to lay out the board and draw it
       4. enter the st=1 countdown (count_left starts at 4, first tick shows 3)
    """
    global step_ms, count_left, count_until, st, left, t_over, _min_ms
    global pause_add, hold_start, pause_lock, limit_now, combo_ms
    # This game's time limit: single is unlimited (endless), 2P is a fixed 60 s
    limit_now = LIMIT_2P if two_p else LIMIT
    left = limit_now
    # Speed table and combo window for this game: 2P uses SPEED_2P (faster base),
    # with the LINK_LV combo tier; single player uses the chosen difficulty
    if two_p:
        step_ms = SPEED_2P[0]
        _min_ms = SPEED_2P[1]
        combo_ms = COMBO_MS[LINK_LV]
    else:
        step_ms = SPEED[lv][0]
        _min_ms = SPEED[lv][1]
        combo_ms = COMBO_MS[lv]
    t_over = 0
    reset()                 # lay out the snake and food
    draw_board()            # draw the starting board
    push()
    count_left = 4          # count from 4: first tick gives 3, which shows "3"
    count_until = 0
    st = 1                  # enter the countdown state


def show_over(timed_out):
    """A game is over (crash or time up): set up the result screen and enter st=3.

       timed_out: True = ran out of time; False = crashed / stopped by hand.
       Single: light the matching LED/icon, vibrate, beep, write the score, done.
       2P: also power the radio to swap scores, and the ending decides
             how long this time we wait for the other score (wait_r is only
             when we switch to the NO REPLY screen; past that we still score):
               time up -> both stop together, the other sends at once, 5 s is enough
               crashed early -> the other still plays, wait the full remaining time
    """
    global st, t_over, next_send, over_at, over_ready, send_left
    global wait_mode, next_wait, wait_r
    over_at = running_time()        # record when the result screen began (for key blocking)
    send_left = 0
    over_ready = 0          # no key input yet, wait for release (see st==3)
    if timed_out:
        rgb(C_TIME)             # time up: soft sky blue
        matrix(ICON_TIME)       # hourglass on the LED matrix
        pulse(200)              # short vibration
        beep(660, 120)          # mid tone
    else:
        rgb(C_DIE)              # crashed: soft amber orange
        matrix(ICON_DEAD)       # cross on the LED matrix
        pulse(500)              # long vibration
        beep(220, 320)          # low tone (sounds like it is all over)
    overlay('TIME UP' if timed_out else 'GAME OVER')   # big text over the board
    if two_p:
        # How long to give the other score (wait_r is only when we switch
        # to NO REPLY; past the window we still take it, nothing is lost):
        #   time up -> both stop together, the other sends at once, 5 s is enough
        #   crashed early -> other still plays, so wait out the remaining time
        if timed_out:
            wait_r = WAIT_OVER_MS
        else:
            wait_r = left * 1000
        ron()                       # radio back on, ready to report the score
        t_over = running_time()     # the wait window starts now
        next_send = 0
        wait_mode = 1
        next_wait = 0
        show_waiting()              # second screen: waiting for the other score

    else:
        # Single-player result: report the score straight to the second screen
        panel(ADDR_3D, 'TIME UP' if timed_out else 'GAME OVER',
              'SCORE ' + str(score), 'TIME ' + str(play_sec) + 'S',
              'KEY=MENU')
    st = 3                          # enter the result state


def show_waiting():
    """Two-player result: the second screen waits until the rival's score arrives.

       Shows the seconds left and which key quits early, so it does not look frozen.
       Once the wait_r window runs out it switches to NO REPLY + PLEASE WAIT
       (meaning "nothing yet, but still waiting") — scores are still taken afterwards.
       Redraws only every WAIT_DSP_MS ms, so the screen is not refreshed too often."""
    global wait_mode, next_wait
    left_s = (wait_r - (running_time() - t_over)) // 1000   # seconds left in the window
    if left_s < 0:
        left_s = 0
    if left_s == 0:
        if wait_mode == 2:
            # already on the timeout screen, just refresh the timer, no 500 ms redraw
            next_wait = running_time() + WAIT_DSP_MS
            return
        wait_mode = 2
        panel(ADDR_3D, 'NO REPLY', 'YOU ' + str(score),
              'PLEASE WAIT', 'DOWN=QUIT')
    else:
        wait_mode = 1
        panel(ADDR_3D, 'WAIT RIVAL', 'PLEASE WAIT',
              'LEFT ' + str(left_s) + 'S', 'DOWN=QUIT')
    next_wait = running_time() + WAIT_DSP_MS


def go_menu():
    """Pack up and back to the first screen (any key at the result, giving up the 2P wait).

       Turns off the radio, the lights and the vibration, and clears all two-player / pause /
       mis-touch state, so nothing carries into the next round. Then shows the first screen."""
    global st, lv, play_sec, left, two_p, peer, ready, peer_ready
    global send_left, over_ready, hold_start, pause_add, pause_lock
    global wait_mode, sel_ready, menu_hold
    roff()                          # radio off
    rgb(C_OFF)                      # RGB LEDs off
    matrix(None)                    # LED matrix off
    PIN_VIB.write_digital(0)        # stop the vibration motor
    st = 0                          # back to the first-screen state
    lv = 1                          # difficulty back to default (medium)
    play_sec = 0
    left = LIMIT
    two_p = 0                       # ---- everything below clears leftovers ----
    peer = -1
    ready = 0
    peer_ready = 0
    send_left = 0
    over_ready = 0
    sel_ready = 0
    hold_start = 0
    pause_add = 0
    pause_lock = 0
    wait_mode = 0
    # We just held the key to come back to the menu, so wait for release
    # before accepting new keys, or it may trigger "pick difficulty / go two-player".
    if all_idle():
        menu_hold = 0
    else:
        menu_hold = 1
    show_menu()


def show_result():
    """Two-player: once the rival's score arrives, compare and update all three screens.

       peer is the rival's score (-1 = not received yet):
         bigger  → YOU WIN + happy face on the LED matrix
         smaller → YOU LOSE + sad face on the LED matrix
         equal   → DRAW; nothing received → NO REPLY (nothing on the LED matrix)
    """
    if peer < 0:
        t = 'NO REPLY'
        l3 = 'RIVAL ?'
        ic = None
    elif score > peer:
        t = 'YOU WIN'
        l3 = 'RIVAL ' + str(peer)
        ic = ICON_WIN
    elif score < peer:
        t = 'YOU LOSE'
        l3 = 'RIVAL ' + str(peer)
        ic = ICON_LOSE
    else:
        t = 'DRAW'
        l3 = 'RIVAL ' + str(peer)
        ic = None
    matrix(ic)          # face on the LED matrix
    overlay(t)          # big word overlaid on the playfield on the main screen
    panel(ADDR_3D, t, 'YOU ' + str(score), l3, 'KEY=MENU')   # details on the second screen


# ============================================================
#  Block 10: boot (here it finally does things; everything above was just definitions)
# ============================================================
# All four direction keys are set to pull-up (pin idles at 1, drops to 0 when pressed);
# otherwise the pins float and readings drift, and the program thinks a key is always held.
for p in (pin13, pin11, pin15, pin5):
    p.set_pull(p.PULL_UP)

# All LEDs off (use rgb(), not raw pins, so the brightness setting stays consistent)
rgb(C_OFF)
# The vibration motor runs on a 1, so make sure it is off at boot
PIN_VIB.write_digital(0)
# The RGB LEDs are dimmed with PWM: set the PWM period to 1 ms (1 kHz),
# and the eye sees no flicker. Some boards reject this command, so try/except covers it.
for _lp in (PIN_R, PIN_G, PIN_B):
    try:
        _lp.set_analog_period(1)
    except:
        pass

# Start both screens: set address -> send init -> clear, one pass for each
set_address(ADDR_3C)
initialize()
clear_oled()
set_address(ADDR_3D)
initialize()
clear_oled()

# ---- global state variables (read them together with the main loop in block 11) ----
# which step the program is on (the "current state" of the state machine)
st = 0          # 0=boot 6=pick-lv 1=countdown 2=play 3=result 4=2P 5=pause
lv = 1          # difficulty (0 slow 1 medium 2 fast)
t0 = 0          # when this round started (used to work out the elapsed time)
play_sec = 0    # how many seconds have been played
left = LIMIT    # seconds left (not used in games without a time limit)
limit_now = LIMIT   # this round's limit in seconds (0=none; set in start_game per mode)

# ---- pause related ----
hold_start = 0              # when the up key started being held (0 = not held)
pause_from = 0              # when this pause started
pause_lock = 0              # after unpausing, release once first so it cannot pause again
pause_add = 0               # total paused milliseconds (to subtract from play time)

# ---- result related ----
send_left = 0               # how many more broadcasts after the rival's score arrives
over_at = 0                 # when the result screen was entered
over_ready = 0              # accept keys only after release plus a short hold
sel_ready = 0               # pick difficulty: accept only after all four keys are released
menu_hold = 0               # just back in a menu/screen: wait for release, avoid mis-taps
wait_mode = 0               # 2P wait for rival score: 0=not shown 1=waiting 2=timed out
next_wait = 0               # next time the waiting screen refreshes

# ---- two-player ----
two_p = 0       # is this round two-player (1=yes)
ready = 0       # whether I have pressed a key to confirm
peer_ready = 0  # whether the rival has confirmed
peer = -1       # the rival's score (-1 = not received yet)
next_h = 0      # next time to re-send the handshake packet
next_send = 0   # next time to re-send my own score
t_link = 0      # when the two-player screen started
t_over = 0      # when the result screen started
wait_r = WAIT_R # wait time for the rival's score (set in show_over from how you died)

# ---- in-game metronome ----
next_step = 0       # when the snake should take its next step
next_blink = 0      # next time the food blinks
next_status = 0     # next time the second screen's numbers refresh
count_left = 3      # how many countdown numbers are left
count_until = 0     # time of the next countdown number
food_on = True      # is the food drawn this frame (False = off, for the blinking effect)

show_menu()         # show the first screen right after boot
boot_music()        # then the little boot tune: rising arpeggio, about 1.2 s in the background


# ============================================================
#  Block 11: main loop (the heart of the whole game; the program spins here forever)
# ============================================================
# What one pass does:
#   1. record the current time now (use it for the whole pass, so time reads stay consistent)
#   2. tick() — switch off vibration / blinking when due
#   3. look at st and run that state's branch; after handling it, continue to the top
# state flow:
#   0 screen --up--> 6 pick lv --ok--> 1 countdown --> 2 play --dead/timeout--> 3 result --any--> 0
#   0 screen --left--> 4 2P handshake --both confirm--> 1 (then as above; after 2 they swap scores)
#   2 playing <--up held 1 s--> 5 pause (single-player only)
while True:
    now = running_time()

    # when due, turn off the vibration and the blinking (just a check, costs no time)
    tick()

    if st == 0:
        # ---- State 0: boot screen (UP = single, LEFT = two-player) ----
        # Coming back from another screen the hand may still be on a key;
        # wait for release first, or that press counts as a new choice.
        if menu_hold:
            if all_idle():
                menu_hold = 0
            continue

        k = key()
        if k == UP:
            # UP = single: screen 2 (left picks difficulty, right pauses tutorial)
            sel_ready = 0
            show_single()
            st = 6
        elif k == LEFT:
            # LEFT = two-player: enter the waiting-for-radio screen (as before).
            # menu_hold: the hand is still on LEFT, so don't read it as "back".
            menu_hold = 1
            two_p = 0
            ready = 0
            peer_ready = 0
            peer = -1
            t_link = now
            next_h = 0
            ron()               # turn on the radio, get ready to handshake
            panel(ADDR_3C, '2 PLAYER', 'PRESS DOWN', 'TO CONFIRM',
                  'LEFT=BACK')
            panel(ADDR_3D, '2P MODE', 'BOTH BOARDS', 'PRESS DOWN', '')
            st = 4
            lv = -1

    elif st == 1:
        # ---- State 1: 3-2-1 countdown (non-blocking: each number on its beat) ----
        # Single player: press LEFT to cancel and go back to difficulty select
        # (one press fewer than screen 1; sel_ready makes the hand release first).
        # Coming from difficulty select the hand is on UP/RIGHT/DOWN, never LEFT.
        # No cancel in two-player: the peer's countdown is already running;
        # if one side quits, the other plays alone and never gets your score.
        if not two_p and key() == LEFT:
            matrix(None)
            sel_ready = 0
            show_single()
            st = 6
            continue
        if now >= count_until:
            count_left = count_left - 1
            count_until = now + COUNT_MS    # when the next number is due
            if count_left > 0:
                beep(660, 60)               # one "beep" per number
                overlay(str(count_left))    # big number over the main board
                # LED matrix shows 3 / 2 / 1 in step
                if count_left == 3:
                    matrix(DIGIT_3)
                elif count_left == 2:
                    matrix(DIGIT_2)
                else:
                    matrix(DIGIT_1)
                # line 3 of the side panel offers cancel (not in two-player)
                panel(ADDR_3D, 'GET READY', 'USE JOYSTICK',
                      '' if two_p else 'LEFT=CANCEL', str(count_left))
            else:
                # count done -> enter state 2 and reset every timer origin
                matrix(None)            # playing now, clear the matrix
                t0 = now                # start of the timer
                next_step = now + step_ms
                next_blink = now + BLINK_MS
                next_status = now
                st = 2
                draw_board()
                push()

    elif st == 2:
        # ---- State 2: playing (5 things per loop, in order) ----
        # 1) Check for pause (hold UP for 1 second; not in two-player --
        #    separate pauses would desync the clocks and unfair the scores)
        if not two_p:
            if pin13.read_digital() == 0:       # UP is being held
                # pause_lock: after resuming, the hand may still be down;
                # it must be released once before timing again, or it re-pauses.
                if not pause_lock:
                    if hold_start == 0:
                        hold_start = now        # just pressed, start timing
                    elif now - hold_start > PAUSE_HOLD_MS:
                        # held for 1 second -> enter pause
                        hold_start = 0
                        pause_lock = 1
                        st = 5
                        pause_from = now        # save pause start (refund on resume)
                        rgb(C_PAUSE)
                        pulse(120)
                        beep(440, 100)
                        overlay('PAUSED')
                        matrix(ICON_PAUSE)
                        panel(ADDR_3D, 'PAUSED', 'UP = RESUME',
                              'DOWN = QUIT', 'SCORE ' + str(score))
                        continue
            else:
                hold_start = 0                  # released, restart timing
                pause_lock = 0

        # 2) Read the stick direction (d=-1 if centred; turn then does nothing)
        need = 0                                # does this loop need a redraw
        d = joy()
        if d >= 0:
            turn(d)

        # 3) Compute play time / check the time limit (limited games only)
        play_sec = (now - t0 - pause_add) // 1000
        if limit_now:
            left = limit_now - play_sec
            if left <= 0:
                left = 0
                show_over(1)                    # time up, go to the result screen
                continue

        # 4) Move the snake one step when due (skip if not -- the non-blocking beat)
        if now >= next_step:
            next_step = now + step_ms           # schedule the next step
            r = step()                          # returns 0 normal, 1 ate, 2 dead
            if r == 2:
                show_over(0)                    # crashed, go to the result screen
                continue
            if r == 1:
                # Ate food: three feedbacks together (all non-blocking)
                food_on = True
                flash_rgb(C_EAT, 300)        # quick cyan-green flash (not steady)
                pulse(60)                   # a light buzz
                # pitch rises with the combo tier (970 -> 1240 Hz),
                # so the sound tells you how many you have stacked
                beep(880 + combo * 90, 80)
            elif r == 3:
                # combo filled, bonus earned: far showier than a normal pickup --
                # longer flash, longer buzz, a long high tone (1568 Hz)
                food_on = True
                flash_rgb(C_EAT, 600)
                pulse(150)
                beep(1568, 160)
            need = 1                        # something changed, redraw later

        # 5) Blink the food when due (on/off alternating, once per 250 ms)
        if now >= next_blink:                   # food blink
            next_blink = now + BLINK_MS
            food_on = not food_on
            need = 1

        # Redraw the main screen only on change (saves power and time)
        if need:
            draw_board()
            push()

        # Refresh the side-panel numbers when due (time/score/len/combo, 200 ms)
        if now >= next_status:                  # side-panel numbers
            next_status = now + STATUS_MS
            # Time-limited games show seconds left, endless ones seconds played;
            # line 4 is combo progress: real progress while fresh, 0 once expired
            # (else it shows 3, then the next pickup restarts at 1 - confusing).
            # 3 s or less left -> shout HURRY to push for the next pickup
            l4 = 'COMBO 0/' + str(COMBO_NEED)
            if combo and combo_dead and now < combo_dead:
                left_c = (combo_dead - now) // 1000
                if left_c <= 3:
                    l4 = 'HURRY! ' + str(left_c) + 'S'
                else:
                    l4 = 'COMBO ' + str(combo) + '/' + str(COMBO_NEED)
            panel(ADDR_3D, 'TIME ' + nn(left if limit_now else play_sec),
                  'SCORE ' + str(score), 'LEN ' + str(length), l4)

    elif st == 5:
        # ---- State 5: paused (single player only can reach here) ----
        k = key()
        if k == UP:
            # Resume: subtract the paused span from the clock, or seconds are lost
            pause_add = pause_add + (now - pause_from)
            st = 2
            rgb(C_OFF)
            matrix(None)
            next_step = now + step_ms           # don't step right after resuming
            draw_board()
            push()
        elif k == DOWN:
            # End this run: treat it as a crash, show the result, then the menu
            matrix(ICON_DEAD)
            show_over(0)

    elif st == 4:
        # ---- State 4: two-player waiting for both confirms (handshake) ----
        # Flow: both pressed DOWN (ready and peer_ready) -> start together;
        # 15 s without a handshake -> show link failure, back to result, then menu.
        # We just came from the menu holding LEFT: wait for release before reading keys,
        # or it is read as "LEFT = go back" and bounces straight to the menu.
        # (Keys only are blocked; the handshake below still runs.)
        if menu_hold:
            if all_idle():
                menu_hold = 0
            k = -1
        else:
            k = key()
        if k == LEFT:
            roff()                      # leaving link mode, radio off
            rgb(C_OFF)
            matrix(None)
            menu_hold = 1
            st = 0
            show_menu()
            continue
        if k == DOWN and not ready:
            ready = 1                   # local player confirmed
            panel(ADDR_3C, 'READY!', 'WAIT OTHER', 'PLEASE WAIT', '')
            panel(ADDR_3D, 'I AM READY', 'WAITING FOR', 'OTHER BOARD', '')
        if ready and now >= next_h:
            # Player presses once; the code quietly re-sends (radio may drop one).
            next_h = now + HELLO_MS
            rmod().send('G')            # 'G' = I am ready
        m = rmod().receive()            # receive the peer's ack (a 'G')
        if m == 'G':
            peer_ready = 1
        if ready and peer_ready:
            # Both confirmed -> start together (same-ms countdown on both boards)
            two_p = 1
            roff()                  # radio off, no comms during play
            lv = LINK_LV
            start_game()
        elif now - t_link > LINK_WAIT:
            # 15 s and still no handshake -> link considered failed
            roff()
            panel(ADDR_3C, 'NO REPLY', 'GO BACK', 'TRY AGAIN', '')
            panel(ADDR_3D, 'LINK FAILED', 'CHECK BOTH', 'ARE POWERED', '')
            st = 3
            two_p = 0
            t_over = now

    elif st == 6:
        # ---- state 6: single-player second screen, choose difficulty ----
        # Came from screen one holding UP: wait for all four keys released first,
        # or a still-held key is read as "slow chosen" and the game starts at once.
        if not sel_ready:
            if all_idle():
                sel_ready = 1
            continue

        k = key()
        if k == UP:
            lv = 0                  # slow
        elif k == RIGHT:
            lv = 1                  # medium
        elif k == DOWN:
            lv = 2                  # fast
        elif k == LEFT:
            # LEFT = back to screen one (menu_hold blocks re-entry to single)
            menu_hold = 1
            sel_ready = 0
            st = 0
            show_menu()
            continue
        else:
            continue                # no key yet, keep waiting
        # Difficulty chosen: go into the 3-2-1 countdown
        sel_ready = 0
        start_game()

    else:
        # ---- state 3: result screen (crash / time up / link failure all land here) ----
        # Two-player: swap scores (ignores "wait for release", keep sending)
        if two_p:
            # [KEY] Do not stop broadcasting just because the peer's score arrived.
            #
            # The one who died first (A) receives a score first: the later one (B) sends
            # its score as soon as it reaches the result screen. But B then goes to
            # receive, and A broadcasts every RESEND_MS ms, so the instant B switches
            # its radio on may fall in the gap between two broadcasts — B gets nothing.
            # If A stopped sending after getting B's score, B would never get A's,
            # and could only wait for the timeout and the NO REPLY screen.
            # (Symptom: the first to die sees the outcome, the second one does not.)
            #
            # So: after receiving the peer's, broadcast a few more times to deliver ours.
            if now >= next_send and (peer < 0 or send_left > 0):
                next_send = now + RESEND_MS
                rmod().send('E' + str(score))   # 'E'+number = my score
                if send_left > 0:
                    send_left = send_left - 1

            m = rmod().receive()                # receive the peer's score
            if m and m[0] == 'E':               # message starting with 'E' = score packet
                try:                            # do not crash on a corrupt packet
                    v = int(m[1:])
                except:
                    v = -1
                if v >= 0 and peer < 0:         # only the first one counts
                    peer = v
                    send_left = RESEND_MORE   # even after receiving, send a few more
                    wait_mode = 0
                    show_result()             # show the outcome

            # Peer score not in: second screen shows wait + seconds left + quit key
            if peer < 0:
                if now >= next_wait:
                    show_waiting()
                # Tired of waiting: press WAIT_QUIT to give up and return to the menu.
                # Only after over_ready — at the crash the hand is usually still on a key,
                # and without this gate the board would exit the instant it dies.
                if over_ready and key() == WAIT_QUIT:
                    go_menu()
                    continue

        # Single and two-player alike: at the crash the hand is usually still on a key,
        # so wait for release, then hold OVER_HOLD_MS, or this press skips the screen
        # and there is no time to read the score.
        if not over_ready:
            if all_idle() and now - over_at > OVER_HOLD_MS:
                over_ready = 1
            continue

        k = key()
        if k >= 0:
            # In two-player before the peer's score, WAIT_QUIT means "give up waiting";
            # otherwise (single, or outcome already shown) any key returns to the menu.
            # Both end at the boot screen, so both go through go_menu().
            go_menu()
