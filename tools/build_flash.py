# -*- coding: utf-8 -*-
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

# Build the "upload" version: same file split as the edit version (still 9 files),
# but with the squeezes below, so it fits on the micro:bit:
#
#   5. rename every func / var / const to the shortest name (the core trick)
#   2. squeeze indent from 4 spaces to 1
#   3. drop spaces that are not needed syntactically
#   4. module names to one letter (config -> C, game_core -> G ...)
#   5. rename every function / variable / constant to the shortest name (the core trick here)
#
# Point 5 saves not only flash but RAM: shorter names mean smaller bytecode,
# so the board uses less RAM at load (on micro:bit RAM runs out before flash).
#
# Usage:
#     python3 build_flash.py            # build snake_flash (split files)
#     python3 build_flash.py --oneshot  # also build snake_oneshot/main.py (single file)
#
# For reading and editing code use snake_l1 (full comments + full names);
# after a change, rerun this script, then upload.

import re
import os
import sys
import shutil
import string
import keyword
import builtins

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
SRC = os.path.join(ROOT, 'src')
DST = os.path.join(ROOT, 'dist')
ONE = os.path.join(ROOT, 'dist_oneshot')

FILES = ['main.py', 'ssd1306.py', 'ssd1306_text.py']

# Our own modules (the two ssd1306 ones are teacher-provided drivers, not renamed)
MINE = ['main']


# ============================================================
#  Step 0: module name -> one letter
# ============================================================
# Must be UPPER case! Lower case hits local variables --
# e.g. in main.py the r of `r = game_core.step()` equals the render alias,
# and it dies with UnboundLocalError at once (hit this trap once).
# Code variables are all lower case, so an upper single letter never clashes.
ALIAS = {}          # single-file build only; this repo ships three files


# ============================================================
#  Step 1: collect all the "forbidden" names for renaming
# ============================================================

# These words need one space after them, else they join the next name
KEYWORDS = set(('if', 'elif', 'else', 'for', 'while', 'def', 'return',
                'import', 'from', 'as', 'in', 'not', 'and', 'or', 'is',
                'global', 'break', 'continue', 'pass', 'try', 'except',
                'lambda', 'yield', 'assert', 'del', 'raise', 'with'))

# A space before/after these symbols can be deleted
OPERATORS = set('=+-*/%<>&|^~')

# The one-file build imports these at the top, so renaming must not take them
FORBIDDEN_EXTRA = set('''display running_time Image i2c music random radio
pin0 pin1 pin5 pin8 pin9 pin11 pin12 pin13 pin14 pin15 pin16
bytearray microbit ssd1306 ssd1306_text'''.split())


def _all_sources():
    d = {}
    for name in FILES:
        d[name[:-3]] = open(os.path.join(SRC, name), encoding='utf-8').read()
    return d


def _module_level_names(src):
    """Find which names this module defines at "top level" (functions, vars, constants).
       Only these get renamed -- locals inside functions are too risky, skipped."""
    names = set()
    names |= set(re.findall(r'^def (\w+)', src, re.M))
    names |= set(re.findall(r'^(_?[A-Za-z]\w*)\s*=', src, re.M))
    for g in re.findall(r'^\s*global (.+)$', src, re.M):
        names |= set(x.strip() for x in g.split(','))
    names.discard('__name__')
    return names


def _literals(src):
    """Pull out every string literal in the source.
       Renaming must avoid them -- if a string happens to contain the name,
       renaming would corrupt the text shown on screen."""
    return re.findall(r'"[^"\n]*"|\'[^\'\n]*\'', src)


def _gen_candidates():
    """Yield candidate names from shortest to longest."""
    for ch in string.ascii_lowercase + string.ascii_uppercase:
        yield ch
    for a in string.ascii_lowercase:
        for b in string.ascii_lowercase:
            yield a + b
    for a in string.ascii_lowercase:
        for d in string.digits:
            yield a + d


def build_rename_map(files, verbose=False, modules=None):
    """Build the "old name -> new name" mapping.

       A new name must never collide with any identifier already in the code
       (locals, external APIs, module aliases, keywords, builtins),
       else we get hidden bugs such as shadowing."""
    srcs = {k: v for k, v in files.items()}
    # Docstrings get deleted, so they are not "string literals";
    # drop them before checking, or we needlessly skip names we could rename
    srcs = {k: re.sub(r'"""[\s\S]*?"""', '', v) for k, v in srcs.items()}

    # Every identifier seen anywhere in the code is off limits
    used = set()
    for s in srcs.values():
        used |= set(re.findall(r'[A-Za-z_]\w*', s))
    used |= FORBIDDEN_EXTRA
    used |= set(keyword.kwlist)
    used |= set(dir(builtins))
    used |= set(ALIAS.values())

    # Rename targets: top-level names of our own modules
    targets = set()
    for m in (modules if modules is not None else MINE):
        targets |= _module_level_names(srcs[m])

    # Names seen in string literals must not change (would corrupt screen text)
    lits = []
    for s in srcs.values():
        lits += _literals(s)
    lits = ' '.join(lits)
    skipped = sorted(n for n in targets
                     if re.search(r'\b' + re.escape(n) + r'\b', lits))
    targets -= set(skipped)

    # Most frequent names go first and get the shortest names (saves most)
    counts = {}
    for n in targets:
        counts[n] = sum(len(re.findall(r'\b' + re.escape(n) + r'\b', s))
                        for s in srcs.values())

    order = sorted(targets, key=lambda n: (-counts[n], n))

    mapping = {}
    gen = _gen_candidates()
    for n in order:
        while True:
            cand = next(gen)
            if cand not in used:
                break
        mapping[n] = cand
        used.add(cand)

    if verbose:
        print('\nRename map (12 most used):')
        for n in order[:12]:
            print('    %-18s -> %-4s  %d uses'
                  % (n, mapping[n], counts[n]))
        if skipped:
            print('    skipped (it also appears inside a string literal):',
                  skipped)
        save = sum(counts[n] * (len(n) - len(mapping[n])) for n in order)
        print('    %d names renamed, about %d bytes saved' % (len(order), save))

    return mapping


# These belong to others: display, radio, music, pins ...
# Method names after them must never be renamed.
# e.g. we have a function show, and display also has a method show,
# without protection display.show() becomes display.l() -> instant crash.
# (Really hit this trap once.)
EXT_OBJ = set("display radio music random microbit i2c Image".split())
EXT_OBJ |= set("pin%d" % i for i in (0, 1, 5, 8, 9, 11, 12, 13, 14, 15, 16))
_EXT_RE = re.compile(r"(?<![\w.])(?:" +
                     "|".join(sorted(EXT_OBJ, key=len, reverse=True)) +
                     r")\.(\w+)")


def protect_ext(code):
    """Hide obj.method forms first so renaming cannot hit them."""
    store = []

    def repl(m):
        store.append(m.group(0))
        return "\x01%d\x01" % (len(store) - 1)

    return re.sub(_EXT_RE, repl, code), store


def restore_ext(code, store):
    if not store:
        return code

    def repl(m):
        return store[int(m.group(1))]

    return re.sub(r"\x01(\d+)\x01", repl, code)


def rename(code, mapping):
    """Rename per the map. Whole words; external methods already protected."""
    code, store = protect_ext(code)
    for old in sorted(mapping, key=len, reverse=True):
        code = re.sub(r'\b' + re.escape(old) + r'\b', mapping[old], code)
    return restore_ext(code, store)


def dump_map(mapping):
    """Save the rename map; test scripts use it to reverse-lookup names."""
    import json
    with open('/data/workspace/sim/rename_map.json', 'w', encoding='utf-8') as f:
        json.dump(mapping, f)


# ============================================================
#  Step 2: drop comments and spaces
# ============================================================

def squeeze(s):
    """Drop spaces outside strings that syntax does not need.

       Only these spots are touched, nothing else, so meaning stays intact:
         . both sides of an operator:  x = 1  ->  x=1
         . after a comma:    f(a, b) -> f(a,b)
         . inside brackets:    f( a ) -> f(a)
       The space after a keyword (if / for / def / return / not / and...) must stay,
       else ifx becomes one name. Leading indent must also stay untouched."""
    out = []
    i = 0
    n = len(s)
    quote = None
    at_line_start = True      # leading indent must be kept byte for byte

    while i < n:
        ch = s[i]

        if ch == '\n':
            out.append(ch)
            at_line_start = True
            i += 1
            continue

        if ch == ' ' and at_line_start:
            out.append(ch)
            i += 1
            continue

        if ch != ' ':
            at_line_start = False

        # Enter / leave a string: copy verbatim, not one char may move
        if quote:
            out.append(ch)
            if ch == '\\':
                if i + 1 < n:
                    out.append(s[i + 1])
                    i += 2
                    continue
            elif ch == quote:
                quote = None
            i += 1
            continue

        if ch in "'\"":
            quote = ch
            out.append(ch)
            i += 1
            continue

        if ch == ' ':
            prev = out[-1] if out else ''
            nxt = s[i + 1] if i + 1 < n else ''

            # one space must stay after a keyword
            if prev in KEYWORDS or prev == ',':
                out.append(ch)
                i += 1
                continue

            # space after an operator: drop (= 1 -> =1, + s -> +s)
            if prev in OPERATORS:
                i += 1
                continue

            # keep only one of repeated spaces (aligned code often has two)
            if nxt == ' ':
                i += 1
                continue

            # space before an operator / comma / closing bracket: drop
            if nxt in OPERATORS or nxt in ',)]}':
                i += 1
                continue

            # space after an opening bracket: drop
            if prev in '([{':
                i += 1
                continue

            # space after a colon (e.g. if x: y): drop
            if prev == ':':
                i += 1
                continue

            out.append(ch)
            i += 1
            continue

        out.append(ch)
        i += 1

    return ''.join(out)


def strip(path):
    """Drop comments, docstrings, blank lines; indent 1 space per level,
       then drop the extra spaces."""
    raw = open(path, encoding='utf-8').read()

    # Drop triple-quoted docstrings (this project uses none as real literals)
    raw = re.sub(r'"""[\s\S]*?"""', '', raw)

    out = []
    in_import = False
    depth = 0          # bracket depth: > 0 means this line is inside brackets

    for line in raw.split('\n'):
        s = line.rstrip()

        # whole-line comment
        if s.strip().startswith('#'):
            continue

        # Keep multi-line import continuations (first line alone leaves a bracket)
        if in_import:
            out.append(s)
            depth += s.count('(') - s.count(')')
            if depth <= 0:
                in_import = False
            continue

        inside = depth > 0

        # inline comment (no string in this project contains #)
        if '#' in s:
            s = s[:s.index('#')].rstrip()

        # blank line
        if not s.strip():
            continue

        if inside:
            # Inside brackets: the indent is only for looks,
            # Python ignores it, so drop it all and save real bytes.
            s = s.strip()
        else:
            # Normal code: indent 4 spaces per level becomes 1 space
            body = s.lstrip(' ')
            ind = len(s) - len(body)
            if ind > 0 and ind % 4 == 0:
                s = ' ' * (ind // 4) + body

        if s.strip().startswith('import ') or s.strip().startswith('from '):
            if s.count('(') - s.count(')') > 0:
                in_import = True

        # Update bracket depth for the next line
        depth += s.count('(') - s.count(')')
        depth += s.count('[') - s.count(']')
        depth += s.count('{') - s.count('}')
        if depth < 0:
            depth = 0

        out.append(s)

    return squeeze('\n'.join(out) + '\n')


def alias(code):
    """Swap module names for one letter (split-file upload build only).
       Must match whole words, or other names get damaged."""
    for full, short in ALIAS.items():
        code = re.sub(r'\bimport ' + full + r'\b',
                      'import ' + full + ' as ' + short, code)
        code = re.sub(r'\b' + full + r'\.', short + '.', code)
    return code


# ============================================================
#  Step 3: build the two upload versions
# ============================================================

def build_split(mapping, verbose=False):
    if os.path.exists(DST):
        shutil.rmtree(DST)
    os.makedirs(DST)

    ta = tb = 0
    print('Per-file build')
    print('%-20s %10s %10s' % ('file', 'source', 'squeezed'))
    print('-' * 44)
    for name in FILES:
        code = strip(os.path.join(SRC, name))
        if name[:-3] in MINE:
            code = alias(code)
        code = rename(code, mapping)
        open(os.path.join(DST, name), 'w', encoding='utf-8').write(code)
        sa = os.path.getsize(os.path.join(SRC, name))
        sb = len(code.encode('utf-8'))
        ta += sa
        tb += sb
        print('%-20s %9d %10d' % (name, sa, sb))
    print('-' * 44)
    print('%-20s %9d %10d  (%.0f%% saved)' % ('total', ta, tb,
                                           100.0 * (ta - tb) / ta))
    print('output:', DST)


def build_oneshot(mapping):
    """Pack all modules into one main.py, no module prefixes. Smallest but ugly."""
    if os.path.exists(ONE):
        shutil.rmtree(ONE)
    os.makedirs(ONE)

    parts = ['''from microbit import (display, running_time, Image, i2c,
 pin0, pin1, pin5, pin8, pin9, pin11, pin12,
 pin13, pin14, pin15, pin16)
import music
import random''']

    for name in ['ssd1306.py', 'ssd1306_text.py', 'config.py',
                 'hardware.py', 'input_ctrl.py', 'game_core.py',
                 'render.py', 'radio_link.py', 'main.py']:
        code = strip(os.path.join(SRC, name))
        # Drop imports (written once at the top after merging)
        lines = []
        skip = 0
        for ln in code.split('\n'):
            if skip > 0:
                skip += ln.count('(') - ln.count(')')
                continue
            t = ln.strip()
            if t.startswith('import ') or t.startswith('from '):
                skip = ln.count('(') - ln.count(')')
                continue
            lines.append(ln)
        parts.append('\n'.join(lines))

    code = '\n'.join(parts)
    code = rename(code, mapping)
    for mod in ('config', 'hardware', 'input_ctrl', 'game_core', 'render',
                'radio_link', 'ssd1306'):
        code = code.replace(mod + '.', '')
    # Whole-word replace, or draw_screen breaks
    code = re.sub(r'\b_scr\b', 'screen', code)

    p = os.path.join(ONE, 'main.py')
    open(p, 'w', encoding='utf-8').write(code)
    print()
    print('single-file fallback: %d bytes' % len(code.encode('utf-8')))
    print('output:', ONE)


if __name__ == '__main__':
    files = _all_sources()
    mp = build_rename_map(files, verbose=True)
    dump_map(mp)
    build_split(mp)
    if '--oneshot' in sys.argv:
        build_oneshot(mp)


def strip_text(src):
    """Like strip() but takes source text instead of a file path.
       build_two.py tweaks a few numbers before squeezing, so it needs this."""
    import tempfile
    fd, tmp = tempfile.mkstemp(suffix='.py')
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as f:
            f.write(src)
        return strip(tmp)
    finally:
        os.remove(tmp)
