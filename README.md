**English** | [中文](README.zh-CN.md)

# Snake Game on micro:bit v2

[![MicroPython](https://img.shields.io/badge/MicroPython-v2-blue.svg)](https://micropython.org)
[![micro:bit v2](https://img.shields.io/badge/micro%3Abit-v2-green.svg)](https://microbit.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

A two-player Snake game for the **micro:bit v2** with a **GamePad expansion
board** and **two SSD1306 OLED displays**: one screen for the playfield, one
for score, timer and combo.

The whole game runs in a single cooperative loop (no threads, no `sleep()`),
so the stick keeps answering while the countdown, the blinking food and the
sound are all running at the same time.

![game states](docs/fsm.png)

---

## Table of contents

- [Features](#features)
- [Hardware](#hardware)
- [Pin map](#pin-map)
- [Controls](#controls)
- [Two-player mode](#two-player-mode)
- [Getting started](#getting-started)
- [Calibration](#calibration)
- [Repository layout](#repository-layout)
- [Building a flashable copy](#building-a-flashable-copy)
- [Tuning the game](#tuning-the-game)
- [Design notes](#design-notes)
- [Project status](#project-status)
- [Contributing](#contributing)
- [License](#license)

---

## Features

- **32 × 16 playfield** drawn on the top half of a 128 × 64 OLED; each cell is
  a 4 × 2 pixel block, so the whole board fits in one 128 × 32 area.
- **Two displays on one I2C bus** (0x3C and 0x3D): board on A, dashboard on B.
- **Analog steering** with a dead zone and one accepted turn per step, so a
  fast stick cannot flip the snake 180° into its own neck.
- **Combo system**: five foods inside the time window give +20 points and
  shorten the step interval; the second screen shows `COMBO n/5`.
- **Three speeds** for single player, and a **60-second radio battle** for two.
- **Feedback on three channels**: RGB LED colour per event, vibration pulses
  and PWM tones whose pitch rises with the combo count. All of them are
  non-blocking — they set a deadline and `tick()` switches them off.

## Hardware

| Part | Notes |
| --- | --- |
| micro:bit v2 | the game needs the v2 (more RAM, speaker, microphone) |
| GamePad expansion board | breaks every pin out, carries the stick and the D-pad |
| 2 × SSD1306 OLED, 128 × 64, I2C | addresses 0x3C and 0x3D on the same bus |
| 2 × AAA batteries or USB | USB is fine while you are testing |

The OLED panels are wired in parallel on the same bus and told apart by their
I2C address. If your modules both come with 0x3C, move the address jumper (or
solder the `SA0` pad) on one of them so that it answers to 0x3D.

## Pin map

| Signal | micro:bit pin | Behaviour |
| --- | --- | --- |
| Stick X / Y | P0 / P1 | analog in, 0–1023 |
| D-pad up / right / down / left | P13 / P11 / P15 / P5 | digital in, pull-up, **active LOW** |
| OLED SDA / SCL | P20 / P19 | I2C at 100 kHz, addresses 0x3C and 0x3D |
| RGB LED R / G / B | P9 / P14 / P16 | **common anode**, PWM 0–1023, inverted |
| Vibration motor | P8 | digital out, active HIGH |
| Buzzer | P12 | PWM tone; the on-board speaker stays silent |

Two of these are easy to get wrong:

- The RGB LED is **common-anode**, so the pin sinks current. A bright colour
  is a *low* duty cycle, and the code writes `write_analog(1023 - level)`.
- Every tone must name `pin=P12`. `music.pitch()` defaults to the on-board
  speaker, which is not connected to the GamePad buzzer.

## Controls

| Where | Input | Action |
| --- | --- | --- |
| Boot screen | stick or D-pad **UP** | single player |
| Boot screen | D-pad **LEFT** | two-player (waiting for radio) |
| Difficulty screen | **UP / RIGHT / DOWN** | slow / medium / fast |
| Difficulty screen | **LEFT** | back to the boot screen |
| In game | analog stick | steer (one accepted turn per step) |
| In game | hold stick **UP** for 1 s | pause |
| Paused | **UP** | resume |
| Paused | **DOWN** | quit to the boot screen |
| Result screen | hold **DOWN** for 0.5 s | back to the boot screen |

Menus read the D-pad; steering is stick only. In two-player, press **DOWN**
on both boards to confirm the link (15 s timeout), and **DOWN** again on the
result screen if the other board stops answering.

## Two-player mode

Both boards are equal peers — there is no master.

1. On both boards, push **LEFT** at the boot screen: each one turns its radio
   on, on **group 7**, and shows `PRESS DOWN TO CONFIRM`.
2. Press **DOWN** on both. Each board broadcasts the handshake string `G`
   every 400 ms until it has heard the other.
3. Once both are ready the radio is switched **off** and the match starts on
   the same countdown. Nothing is transmitted while playing, so the two boards
   cannot interfere with each other.
4. At the end each board broadcasts `E<score>` every 600 ms, up to five extra
   times, until the other score arrives. The result screen shows `YOU WIN`,
   `YOU LOSE`, `DRAW` or `NO REPLY`.

If the link is not established within 15 s the screen shows `LINK FAILED` and
the board returns to the menu.

## Getting started

1. Install the micro:bit MicroPython firmware (v2) if you have not already:
   <https://microbit.org/get-started/first-steps/set-up/>.
2. Connect the micro:bit to the GamePad board and the two OLED panels.
3. Copy the three files in `src/` to the board — either with the
   [micro:bit Python editor](https://python.microbit.org) (drag and drop), or
   with `mpremote`:

   ```bash
   mpremote cp src/main.py src/ssd1306.py src/ssd1306_text.py :
   mpremote reset
   ```

   All three files must sit in the same folder, because `main.py` imports the
   other two.
4. The board plays a short boot jingle and shows the boot screen.

`src/main.py` is the readable version, with comments — that is the file to
read or to change. For the board itself you can also use the smaller build
described below.

## Calibration

Every GamePad stick rests at a slightly different value and some boards have
an inverted axis. The game therefore ships with the **middle of the analogue
range** (`512`) and a dead zone of `70`, which is good enough for most boards.

If the snake drifts while you are not touching the stick, or if a direction is
reversed, measure your board and drop the numbers into a `calib.py` next to
`main.py`:

```bash
cp src/calib.example.py calib.py     # then edit the five values
```

```python
# calib.py
XC = 529      # measured X centre
YC = 530      # measured Y centre
DEAD = 70     # ignore offsets smaller than this
XF = 0        # 1 = X axis is reversed
YF = 1        # 1 = Y axis is reversed
```

`src/main.py` picks the file up if it exists and silently keeps the defaults
if it does not, so the same source runs on any board.

The measuring tool is included: copy the three files in `tools/calibrate/` to
the board and follow [docs/CALIBRATION.md](docs/CALIBRATION.md). Screen A
draws a cross that follows the stick; screen B prints the live reading, the
measured centre and the range, so you can write the numbers down and press
**DOWN** to freeze them.

## Repository layout

```
.
├── src/                     code that runs on the micro:bit
│   ├── main.py              the game — one cooperative loop, no sleep()
│   ├── ssd1306.py           minimal I2C driver for one OLED panel
│   ├── ssd1306_text.py      5 × 5 bitmap text drawn on top of that driver
│   └── calib.example.py     per-board stick centres; rename to calib.py
├── tools/                   code that runs on your PC (except calibrate/)
│   ├── build.py             writes a trimmed, renamed copy into dist/
│   ├── build_flash.py       the comment stripper and name shortener it calls
│   └── calibrate/           measuring tool — flash this instead of the game
│       ├── main.py          live stick position, range and centre on two panels
│       ├── ssd1306.py       same driver as src/, kept so the folder is standalone
│       └── ssd1306_text.py  same text helper as src/
├── docs/                    background reading
│   ├── CALIBRATION.md       step by step: measure a board, fill in calib.py
│   └── fsm.png              the seven states, as a picture
├── dist/                    output of tools/build.py — generated, not tracked
├── .github/                 issue and pull request templates
├── CONTRIBUTING.md          how to report a bug or propose a change
├── LICENSE                  MIT
├── README.md                English (this file)
└── README.zh-CN.md          Chinese translation
```

## Building a flashable copy

The micro:bit has little free file space and MicroPython compiles source to
bytecode in RAM, so a comment-free copy is worth having:

```bash
python3 tools/build.py
```

This writes `dist/main.py`, `dist/ssd1306.py` and `dist/ssd1306_text.py`
(about 12 KB in total instead of 70 KB of source), then copy those three files
to the board. Every output file is compiled before it is written, so a broken
squeeze fails the build instead of the board.

Add `--plain` to copy the files without squeezing them.

## Tuning the game

The constants sit at the top of `src/main.py`:

| Constant | Meaning |
| --- | --- |
| `JOY_XC`, `JOY_YC`, `JOY_DEAD`, `JOY_XF`, `JOY_YF` | stick centre, dead zone, axis inversion |
| `SPEED` | step interval per difficulty, single player (`380 / 280 / 240` ms) |
| `SPEED_2P` | step interval for both players (`270` ms) |
| `FOOD_SCORE` | points per food (`5`) |
| `COMBO_NEED`, `COMBO_BONUS`, `COMBO_UP`, `COMBO_MS` | combo length, bonus, speed-up, time window |
| `LIMIT`, `LIMIT_2P` | match length (`0` = endless, `60` s for two players) |
| `RG` | radio group for the two-player link (`7`) |

## Design notes

- **One loop, one state variable.** `st` says which of the seven screens is
  running. Each pass reads the clock once, clears any feedback whose deadline
  has passed, and runs exactly one branch — the other six cost nothing.
- **One framebuffer for two panels.** 513 bytes are drawn once and pushed to
  0x3C and 0x3D in turn. Two buffers plus a 64-cell snake do not fit in the
  128 kB of RAM; sharing the buffer is what makes the second screen free.
- **The snake body is a ring buffer.** Two `bytearray`s hold the coordinates,
  so memory does not grow with the length of the snake.

## Project status

The game runs on the GamePad expansion board with two SSD1306 panels; that is
the hardware it was written and tested against. Other sticks differ only in
their centre and axis direction, which is what `calib.py` is for.

- `src/` is the readable version — the one to read, change and copy to a board.
- `dist/` is generated by `tools/build.py` and is not tracked.
- Two-player mode needs two boards of the same kind on radio group 7.
- Not included: recorded sound, high-score storage, ports to other boards.

## Contributing

Bug reports and small pull requests are welcome — see
[CONTRIBUTING.md](CONTRIBUTING.md). Two rules the code keeps: no `sleep()`, and
nothing blocks the loop.

## License

MIT — see [LICENSE](LICENSE).
