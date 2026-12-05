**English** | [中文](README.zh-CN.md)

# Snake Game on micro:bit v2

[![MicroPython](https://img.shields.io/badge/MicroPython-v2-blue.svg)](https://micropython.org)
[![micro:bit v2](https://img.shields.io/badge/micro%3Abit-v2-green.svg)](https://microbit.org)
[![License: GPLv3](https://img.shields.io/badge/License-GPLv3-blue.svg)](LICENSE)

A two-player Snake game for the **micro:bit v2** with a **GamePad expansion
board** and **two SSD1306 OLED displays**: one screen for the playfield, one
for score, timer and combo.

The whole game runs in a single cooperative loop (no threads, no `sleep()`),
so the stick keeps answering while the countdown, the blinking food and the
sound are all running at the same time.

[![Watch the demo](https://i.ytimg.com/vi/wsjEH_T6nhI/hqdefault.jpg)](https://youtu.be/wsjEH_T6nhI)

*Demo video: the game running on the hardware — both OLED panels, the combo
sound and the result screen.*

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

This walkthrough starts at a bare micro:bit and ends with the game running on
the board. Each step assumes the one before it.

### What you need

- a **micro:bit v2** — a v1 has 16 kB of RAM and will not run this
- the **GamePad expansion board** with the analogue stick and the D-pad
- **two SSD1306 128 × 64 OLED panels** (I2C, addresses `0x3C` and `0x3D`)
- 2 × AAA cells in the holder, or USB power
- a USB **data** cable — charge-only cables are the usual reason the board never appears
- **Chrome or Edge** for the browser editor (Firefox and Safari have no WebUSB)

### 1. Flash the board from the browser

There is nothing to download and nothing to install. Open
<https://python.microbit.org/> in **Chrome or Edge** — the editor talks to the
board over WebUSB — plug the micro:bit in with a USB **data** cable and press
**Connect**.

Press **Send to micro:bit** once: the editor writes the MicroPython runtime and
your program to the board in one go, so a board straight out of the box needs no
other preparation. If the button is greyed out, the browser is not Chromium-based
or the cable is charge-only.

> The drive that used to appear in Explorer is not used by this route. If you
> prefer dragging a `.hex` file, the editor's **Save** menu can still produce one.

### 2. Connect the hardware

Push the micro:bit into the GamePad edge connector with the LED matrix facing
you, plug both panels into the I2C header and connect power. The two panels
share SDA = P19 and SCL = P20 and differ only in address; see
[Pin map](#pin-map).

### 3. Put the game on the board

The board runs `main.py` when it boots, and that file imports the two drivers
**by name**, so all three must end up on the board with exactly these names:

| File in this repository | Name on the board | Notes |
| --- | --- | --- |
| `src/main.py` | `main.py` | the readable game — paste this into the editor |
| `src/ssd1306.py` | `ssd1306.py` | I2C driver — add it to the board filesystem |
| `src/ssd1306_text.py` | `ssd1306_text.py` | 5 × 5 text — add it to the board filesystem |
| `src/calib.example.py` | `calib.py` | optional per-board values, see [Calibration](#calibration) |
| `tools/calibrate/*.py` | the same three names | measuring tool; replaces the game |
| `dist/*.py` | the same three names | trimmed build; replaces the readable copy |

**Program:** open `src/main.py`, copy it into the editor and press **Send to
micro:bit**. That is the whole game.

**Drivers:** open **Load/Save → Files** in the editor's menu, drag `ssd1306.py`
and `ssd1306_text.py` into the list (or use *Add a file to the filesystem*).
They are written straight to the board, and the status bar shows the free space.
Press **Send to micro:bit** once more so the board restarts with the modules in
place.

**What you should see:** a short boot jingle, the menu on screen A and the score
panel on screen B. Push the stick up to start a single-player game.

> There is only ever one `main.py` on the board. The game, the measuring tool
> and the trimmed build share that filename, so loading one replaces the other -
> the drivers stay where they are.

<details>
<summary>Prefer the command line?</summary>

With Python 3 and `mpremote` installed (`pip install mpremote`), the same three
files can be copied without the browser:

```bash
mpremote cp src/main.py :main.py
mpremote cp src/ssd1306.py :ssd1306.py
mpremote cp src/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

</details>

## Calibration

The stick on every GamePad rests at a slightly different value, and some boards
read one axis backwards. Instead of shipping a build per board, the game starts
from the middle of the analogue range (`512`) with a dead zone of `70`, which is
close enough for most sticks: the two boards used during development rested at
`493 / 523` and `529 / 530`, both well inside the dead zone.

Measure a board when

- the snake drifts while you are not touching the stick, or
- a direction is reversed (`UP` shows up as `DOWN`, `LEFT` as `RIGHT`).

### Running the measuring tool

The tool uses the same three filenames as the game, so it simply replaces the
game on the board: paste `tools/calibrate/main.py` into the editor and press
**Send to micro:bit**. The drivers already on the board keep working; the copies
inside the folder are only there so the tool can also be flashed on its own.

<details>
<summary>Prefer the command line?</summary>

```bash
mpremote cp tools/calibrate/main.py :main.py
mpremote cp tools/calibrate/ssd1306.py :ssd1306.py
mpremote cp tools/calibrate/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

</details>

1. The first 3 s show `1 KEEP STILL` on screen B — take your hands off.
2. Then `2 PUSH ROUND`: push the stick slowly around a full circle, so the tool
   sees every corner of its range.
3. Screen A draws a cross that follows the stick; screen B shows the live
   middle and both ranges.
4. Press **DOWN** in phase 2 to freeze the numbers (`X-CTR`, `Y-CTR` and the two
   ranges) — they are printed over serial as well. **DOWN** again resumes,
   **UP** measures from the start.

### Filling in calib.py

Copy `src/calib.example.py` to `calib.py` and edit the five values.

```python
# calib.py
XC = 529      # X centre - X-CTR from the tool
YC = 530      # Y centre - Y-CTR from the tool
DEAD = 70     # ignore offsets smaller than this
XF = 0        # 1 = X axis reversed (the cross moves the wrong way)
YF = 1        # 1 = Y axis reversed
```

Put it on the board through **Load/Save → Files**, next to `main.py`, then press
**Send to micro:bit**. Adding it as a project file in the editor works too.

<details>
<summary>Prefer the command line?</summary>

```bash
mpremote cp calib.py :calib.py
mpremote cp src/main.py :main.py
mpremote reset
```

</details>

`main.py` imports `calib` inside a `try` and silently keeps the defaults when
the file is missing, so the same source still runs on an uncalibrated board.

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
│   ├── BUILDING.md          the two build tools, and where every file goes
│   ├── CALIBRATION.md       step by step: measure a board, fill in calib.py
│   └── fsm.png              the seven states, as a picture
├── dist/                    output of tools/build.py — generated, not tracked
├── .github/                 issue and pull request templates
├── CONTRIBUTING.md          how to report a bug or propose a change
├── LICENSE                  GPL-3.0
├── README.md                English (this file)
└── README.zh-CN.md          Chinese translation
```

## Building a flashable copy

The readable source is about 70 KB; the trimmed build is about 12 KB, which
leaves noticeably more room on the board and is what you would keep there day
to day.

```bash
python tools/build.py
```

Full details — which file has to sit where, what the printed sizes mean, and
what to do when a build fails — are in
[docs/BUILDING.md](docs/BUILDING.md).

The script strips comments, shortens identifiers and compiles every output
before writing it, so a broken squeeze fails on the computer instead of on the
board. It writes `dist/main.py`, `dist/ssd1306.py` and `dist/ssd1306_text.py`
— the same three names again:

```bash
mpremote cp dist/main.py :main.py
mpremote cp dist/ssd1306.py :ssd1306.py
mpremote cp dist/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

`src/calib.py` is not part of the build: it is personal to your board, and you
copy it once by hand. Add `--plain` to strip comments without shortening
identifiers.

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

Copyright (C) 2026 TANG Jiayi, JIANG Nan, LIU Siyan, ZHOU Chengcheng.

This project is free software under the **GNU General Public License v3.0**
(GPL-3.0). The full text is in [LICENSE](LICENSE).

What that means in practice:

- **You can** run it, read it, change it and share it, commercial use included.
- **If you share a modified version**, it has to stay under the GPL, and its
  source has to be available to whoever receives it. Shipping a board with a
  modified copy on it counts as sharing.
- **Using it yourself** - on your own board, at home or in a classroom - asks
  nothing of you: no registration, no fee, no obligation to publish anything.
- **No warranty**: the game is provided as is, and the authors are not liable
  for anything it does.

The two OLED drivers and the build scripts carry the same licence, so
improvements to them stay open for the next person with a micro:bit and a
GamePad.
