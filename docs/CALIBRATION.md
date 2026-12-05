# Calibrating the stick

Every GamePad stick rests at a slightly different value, and on some boards one
axis points the wrong way. The game itself works with defaults (centre `512`,
dead zone `70`), but if the snake drifts on its own or a direction is reversed,
measure your board and write the numbers into `calib.py`.

You need: the board with the GamePad and the two OLED screens, and about two
minutes.

---

## 1. Load the measuring tool

Copy the three files in `tools/calibrate/` to the micro:bit — `main.py`,
`ssd1306.py` and `ssd1306_text.py` — then reset the board.

```
tools/calibrate/main.py
tools/calibrate/ssd1306.py
tools/calibrate/ssd1306_text.py
```

The program starts a short countdown and then runs in two stages:

| Stage | What it does | Length |
| --- | --- | --- |
| 1 | collect the range while you move the stick | 3 s |
| 2 | show the numbers; **DOWN** freezes / unfreezes them | until you reset |

## 2. Let the stick rest

Do not touch the stick while the tool starts. Screen A (address `0x3C`) draws a
cross that follows the stick; screen B (address `0x3D`) shows live numbers.

When the hand is off the stick the cross must sit near the middle of screen A.
If it drifts to an edge on its own, that is exactly the problem this tool
measures.

## 3. Move the stick to its four corners

During stage 1, push the stick fully up, down, left and right a few times —
slowly, all the way to the rim. The tool records the smallest and largest
reading on each axis.

Stage 2 starts with the numbers frozen. Write them down from screen B:

```
X-CTR 493      Y-CTR 523
X 0008-0986    Y 0020-1008
```

| Line | Meaning | Goes into |
| --- | --- | --- |
| `X-CTR`, `Y-CTR` | the reading with the stick at rest | `XC`, `YC` |
| `X a-b`, `Y a-b` | the range you actually reached | not needed by the game |
| `PUSH:` | which direction the stick is being pushed | used to spot a reversed axis |

If `PUSH:` says `DOWN` while you are pushing **up**, the Y axis is reversed.

The tool mirrors the Y axis for display (`FLIP_Y = 1`) because the GamePad we
used reports Y upside down, so on that board `UP` is the correct reading. Push
the stick up once and check:

- the cross goes **up** and `PUSH` says `UP` — the display is right for this
  board; copy the same flip into the game, `YF = FLIP_Y` (so `YF = 1`);
- the cross goes **down** while you push up — this pad is *not* inverted: set
  `FLIP_Y = 0` in the tool, push again, and the cross will follow your hand.
  This board then needs `YF = 0` in the game.

Left and right have no switch in the tool. If the cross goes left when you
push right, the X axis is reversed: set `XF = 1` in `calib.py`.

## 4. Write the numbers into the game

Next to `src/main.py` create a file called `calib.py` (copy the template):

```bash
cp src/calib.example.py src/calib.py
```

and fill in the five values:

```python
# calib.py  —  measured on the board I am using
XC = 493      # X centre from the tool
YC = 523      # Y centre from the tool
DEAD = 70     # ignore offsets smaller than this
XF = 0        # 1 = X axis reversed
YF = 1        # 1 = Y axis reversed
```

Upload `calib.py` together with the three game files. If the file is missing
the game keeps its defaults and still runs — it just may feel less precise.

## 5. Check it in the game

Start a single-player game and let go of the stick: the snake must walk
straight and keep walking straight. Push each direction once and make sure the
snake turns the way you pushed.

Still wrong? Two things to try, in this order:

1. Move the dead zone up (`DEAD = 80`) — a worn stick can have a wide rest
   area. Too large a value makes the snake feel slow to react.
2. Set `XF` / `YF` for the axis that is reversed, then re-check.

## Notes

- The two values that matter most are `XC` and `YC`. The range lines only tell
  you whether the stick reaches the rim; the game does not use them.
- Do not copy another board's numbers. Two GamePads of the same model routinely
  rest twenty counts apart.
- The tool and the game must agree on the dead zone if you want the same feel:
  the game uses `JOY_DEAD = 70`, the tool ships with `DEAD = 70`.
- `calib.py` is ignored by git (see `.gitignore`) — it describes one physical
  board, not the project.
