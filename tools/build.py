# -*- coding: utf-8 -*-
# Copyright (c) 2026 TANG Jiayi, JIANG Nan, LIU Siyan, ZHOU Chengcheng
# Licensed under the GNU General Public License v3.0 (GPL-3.0)

"""Build a flashable copy of the game.

    src/*.py  ──►  dist/*.py

The micro:bit has very little free file system space, so the source files
carry a lot of teaching comments that we do not want on the board. This
script copies the three files into dist/ and (by default) squeezes them
with tools/build_flash.py: comments are stripped and identifiers are
shortened, which also shrinks the bytecode and therefore RAM use.

Every output file is compiled before it is accepted, so a broken squeeze
fails the build instead of the board.

Usage
-----
    python3 tools/build.py              # squeeze (recommended)
    python3 tools/build.py --plain      # copy the files unchanged
"""

import argparse
import os
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'src')
DIST = os.path.join(ROOT, 'dist')

FILES = ('main.py', 'ssd1306.py', 'ssd1306_text.py')


def read(path):
    with open(path, encoding='utf-8') as fh:
        return fh.read()


def main():
    ap = argparse.ArgumentParser(description='Build a flashable copy.')
    ap.add_argument('--plain', action='store_true',
                    help='copy the files without squeezing them')
    args = ap.parse_args()

    missing = [f for f in FILES if not os.path.exists(os.path.join(SRC, f))]
    if missing:
        sys.exit('missing source file(s): %s' % ', '.join(missing))

    bf = None
    if not args.plain:
        sys.path.insert(0, HERE)
        import build_flash as bf

    if os.path.isdir(DIST):
        shutil.rmtree(DIST)
    os.makedirs(DIST)

    total = 0
    for name in FILES:
        path = os.path.join(SRC, name)
        src = read(path)
        if args.plain:
            out = src
        elif name == 'main.py':
            # main.py is ours: strip, then shorten every name we own
            out = bf.rename(bf.strip_text(src),
                            bf.build_rename_map({'main': src}, modules=['main']))
        else:
            # drivers come from the course; only strip and squeeze them
            out = bf.squeeze(bf.strip(path))

        try:
            compile(out, name, 'exec')
        except SyntaxError as exc:
            sys.exit('%s: the squeezed file does not compile: %s' % (name, exc))

        dst = os.path.join(DIST, name)
        with open(dst, 'w', encoding='utf-8', newline='\n') as fh:
            fh.write(out)
        size = os.path.getsize(dst)
        total += size
        print('  %-16s %6d bytes' % (name, size))

    print('\n  %-16s %6d bytes (%.1f KB)' % ('total', total, total / 1024.0))
    print('\nCopy the three files in dist/ to the micro:bit at the same time.')


if __name__ == '__main__':
    main()
