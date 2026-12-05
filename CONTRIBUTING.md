# Contributing

Thanks for taking a look. This is a small hobby project, so anything that makes
it easier to build, easier to read or less surprising on real hardware is
welcome — bug reports included.

## Before you open an issue

- Read the [README](README.md) and [docs/CALIBRATION.md](docs/CALIBRATION.md)
  first. A snake that drifts on its own is almost always a stick centre, not a
  bug: measure the board and set the numbers in `calib.py`.
- Make sure the three files are in the **same folder** on the board. If
  `main.py` imports fail, nothing else works.
- Try the readable version in `src/` before the squeezed one in `dist/`. If the
  readable version works and `dist/` does not, that is a build bug and worth
  reporting on its own.

## Reporting a bug

Please include:

1. What you did, step by step, and what you expected instead.
2. The exact text on both screens at the moment it went wrong.
3. Your setup: micro:bit version, MicroPython version (REPL: `import os;
   os.uname()`), GamePad board, OLED modules and their I2C addresses.
4. The five values in your `calib.py`, if you use one.
5. Whether you were running `src/` or `dist/`.
6. Single player or two players — and for two players, whether both boards were
   on the same radio group.

Screenshots of the OLED panels are very helpful. So is the serial output if you
opened a REPL.

## Sending a change

1. Fork, then branch from `main` (`fix/combo-timer`, `feat/pause-icon`, …).
2. Keep the two design rules that the whole game rests on:
   - **no `sleep()`** — every delay is a deadline compared against
     `running_time()`;
   - **nothing blocks** — lights, vibration and sound set a deadline and let
     `tick()` switch them off.
3. Write comments in English and explain *why*, not *what*. The readable source
   in `src/` is the one people learn from.
4. Do not add third-party dependencies: the board only has `microbit`,
   `music`, `radio` and the two local drivers.
5. Keep `src/main.py`, `src/ssd1306.py` and `src/ssd1306_text.py` runnable as
   they are, copied straight to the board.
6. Run the build before opening the pull request:

   ```bash
   python3 tools/build.py
   ```

   It compiles every output file, so a broken squeeze fails here instead of on
   the board.
7. Open the pull request with a short description of the change and how you
   tested it (hardware, both modes if relevant).

## Code style

- Four spaces, no tabs; lines around 88 characters.
- `snake_case` for functions and variables, `UPPER_CASE` for constants that are
  meant to be tuned at the top of `main.py`.
- One screen, one job: the playfield never draws text, the dashboard never
  draws the board.
- If you change a timing constant, say in the pull request what it was measured
  against.

## Not in scope

- Ports to other boards that need extra drivers — open an issue first, so the
  structure can be discussed before the code.
- Anything that requires a build system, a package manager or a network
  connection at runtime.
