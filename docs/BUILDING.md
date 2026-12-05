# Building the game

Two scripts turn the readable source in `src/` into the three small files that
go on the board. You only ever run one of them.

| | `tools/build.py` | `tools/build_flash.py` |
| --- | --- | --- |
| what it is | the build you run | the library it calls |
| reads | `src/main.py`, `src/ssd1306.py`, `src/ssd1306_text.py` | same three files |
| writes | `dist/` — the same three names | only when run on its own |
| checks | compiles every output before writing it | — |
| when to use | always | almost never; see §6 |

## 1. Where the files have to sit

The paths are resolved from the script file, not from the directory you happen
to be in, so `cd` anywhere is safe. The layout, however, is fixed:

```
Snake Game for Microbit V2/
├── src/
│   ├── main.py            ← read, edited, and built from
│   ├── ssd1306.py
│   └── ssd1306_text.py
├── tools/
│   ├── build.py           ← the one you run
│   └── build_flash.py     ← imported by build.py; must stay in this folder
└── dist/                  ← created by the build; deleted and rebuilt each run
```

Why each rule exists:

| Rule | Reason | What breaks if you move it |
| --- | --- | --- |
| `build.py` and `build_flash.py` stay in the same folder | `build.py` does `sys.path.insert(0, HERE)` then `import build_flash` | `ModuleNotFoundError: build_flash` |
| the three source files keep their names | the names are listed in `FILES` in `build.py` | `missing source file(s): …` |
| the built files keep the same names | `main.py` does `import ssd1306`, and the board looks for `main.py` at boot | the board shows a blank screen or `ImportError` |
| `src/calib.py` is **not** part of the build | the build only handles the three files above | the game runs with the default centre (512) |
| `dist/` is never edited by hand | the folder is wiped at the start of every build | your edit disappears on the next build |
| the first line of both tools stays `# -*- coding: utf-8 -*-` | PEP 263 puts the encoding declaration in the first two lines; the licence header sits below it | the licence header would become the coding line |

`src/calib.py` is personal to your board and tiny, so it is copied to the board
once and left there — rebuild and re-copy it only when you change boards.
See [CALIBRATION.md](CALIBRATION.md).

## 2. Run the build

```bash
python tools/build.py          # squeeze (what you normally want)
python tools/build.py --plain  # copy the files unchanged, for debugging
```

On macOS and Linux the interpreter is usually `python3`; both work, and the
command can be run from any directory.

Expected output on this source tree:

```
  main.py           10837 bytes
  ssd1306.py         1004 bytes
  ssd1306_text.py     524 bytes

  total             12365 bytes (12.1 KB)

Copy the three files in dist/ to the micro:bit at the same time.
```

A few things worth knowing:

- Exit code `0` and a printed table mean the build succeeded. Any other exit
  code comes with one line saying what went wrong.
- `--plain` copies `src/` as it is (about 70 KB). Use it only to rule the
  squeeze out when something behaves differently on the board.
- The numbers drift slightly when you edit `src/main.py`; ±100 bytes is normal.
- A build that fails **leaves the previous `dist/` deleted**, because the folder
  is cleared before the files are written. Build again after fixing the error.

## 3. What the squeeze does

`build.py` calls `build_flash.py` for each file:

1. strip comments and docstrings;
2. shorten every function, variable and constant name the project owns to one
   or two characters;
3. squeeze the indentation to one space and drop the spaces the syntax does not
   need;
4. compile the result — a file that does not compile is never written.

Shorter names save flash **and** RAM: MicroPython keeps the bytecode in RAM, and
on the micro:bit RAM runs out before flash does.

One subtlety worth keeping in mind if you ever edit the tools: the rename map is
built from the **original** text (`build_rename_map({'main': src}, …)`), not from
the stripped text. Building it from the stripped text loses the context of
keyword arguments such as `pin=` in `music.pitch(...)`, and the renamed call
then fails at run time with a `TypeError`. That is why the comment sits on those
lines in `build.py`.

## 4. Putting the result on the board

Copy all three files in one go; the game does not run with only `main.py`.

```bash
mpremote cp dist/main.py :main.py
mpremote cp dist/ssd1306.py :ssd1306.py
mpremote cp dist/ssd1306_text.py :ssd1306_text.py
mpremote reset
```

From the browser editor: paste `dist/main.py` into the editor and press **Send**,
then drop the two drivers into the file panel (**Load/Save → Files**) and press
**Send** again. `calib.py`, if you use one, goes up the same way.

## 5. Checking a build without a board

There is no test harness in the repository. Three checks catch almost
everything:

1. the build printed three sizes and a total — no message means no output;
2. `dist/main.py` opens and looks like code (comments gone, names short);
3. the three files are all present — `dir dist` / `ls dist`.

If the game builds but misbehaves on the board, the build is usually innocent:
comments and names do not change behaviour. Look at `calib.py` first, then at
the wiring.

## 6. Running `build_flash.py` on its own

`tools/build_flash.py` is the library, and the repository calls only its
functions. Run on its own it prints the rename map it would use and rebuilds
`dist/` from every source file it finds — useful when you want to see which name
became which, and not much else.

```bash
python tools/build_flash.py             # print the map, write dist/
python tools/build_flash.py --oneshot   # also try a single-file build
```

`--oneshot` is an experiment left over from the original project: it writes
`dist_oneshot/main.py`, a single file with the two drivers inlined. The shipped
build is the three-file split, so treat `--oneshot` as a curiosity rather than a
supported path.

## 7. Troubleshooting

| Symptom | Cause | Fix |
| --- | --- | --- |
| `missing source file(s): main.py` | a source file was renamed or moved out of `src/` | restore the exact names |
| `ModuleNotFoundError: build_flash` | `build_flash.py` is not next to `build.py` | put both in `tools/` |
| `the squeezed file does not compile` | a syntax error in `src/` — the build refuses to write it | fix the source, build again |
| `PermissionError` while clearing `dist/` | a file in `dist/` is open in an editor, or a virus scanner holds it | close it and rebuild |
| the board shows a blank screen | only `main.py` was copied | copy all three |
| `ImportError: no module named 'ssd1306'` | the driver was not copied, or has another name | copy it as `ssd1306.py` |
| the board runs out of space while copying | the `--plain` build was copied | rebuild without `--plain` |
| the stick or the sound is wrong | build is fine; the board is not calibrated | see [CALIBRATION.md](CALIBRATION.md) |
