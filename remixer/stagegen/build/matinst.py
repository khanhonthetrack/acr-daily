# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Change a scalar parameter of a cooked material instance.

A cooked MaterialInstanceConstant keeps its scalar parameters as
(FName index, FName number, association byte, index int32 = -1, value
float32), and the same values again in its cached uniform expression data
(what the renderer uses). Both are changed: the parameter by its name, the
cached copies by the old value's exact bits, but only where they sit among
other floats: the same bits also turn up in integer data (2048.0 is
00 00 00 45, an index 0x45 followed by zeros), and changing those corrupted
the material (the game stopped with "Unknown preshader opcode").
"""

from __future__ import annotations

import math
import struct


def _among_floats(b, j: int, words: int = 3) -> bool:
    """Do the words either side of b[j:j+4] read as ordinary floats (zero or
    1e-3..1e7 in size; small integers read as denormals and fail)?"""
    nonzero = 0
    for k in [*range(-words, 0), *range(1, words + 1)]:
        o = j + 4 * k
        if o < 0 or o + 4 > len(b):
            return False
        w = b[o : o + 4]
        if w == b"\0\0\0\0":
            continue
        (f,) = struct.unpack("<f", w)
        if not (math.isfinite(f) and 1e-3 <= abs(f) <= 1e7):
            return False
        nonzero += 1
    return nonzero >= words


def set_scalar(b: bytes, names: list[str], param: str, value: float) -> tuple[bytes, float, int]:
    """(new export bytes, old value, copies changed). Raises KeyError if the
    instance has no such parameter."""
    full = next((n for n in names if n == param or n.startswith(param + " (")), None)
    if full is None:
        raise KeyError(param)
    idx = names.index(full)
    head = struct.pack("<ii", idx, 0)
    i = b.find(head)
    while i >= 0:
        # association (1 byte), index -1, then the value
        if b[i + 9 : i + 13] == b"\xff\xff\xff\xff":
            break
        i = b.find(head, i + 1)
    if i < 0:
        raise KeyError(param)
    old_bits = b[i + 13 : i + 17]
    (old,) = struct.unpack("<f", old_bits)
    new_bits = struct.pack("<f", value)
    out = bytearray(b)
    out[i + 13 : i + 17] = new_bits
    n = 1
    j = b.find(old_bits)
    while j >= 0:
        if j != i + 13 and _among_floats(b, j):
            out[j : j + 4] = new_bits
            n += 1
        j = b.find(old_bits, j + 1)
    return bytes(out), old, n
