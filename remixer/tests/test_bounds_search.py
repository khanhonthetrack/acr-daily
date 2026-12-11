# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Finding a static mesh's bounds copies in its export (they are rewritten when
the mesh moves). A mesh centred on its pivot keeps only extent and radius in
its bounds property (unversioned data leaves zero members out); taking the
24 bytes before them for an origin overwrote other property data and made
ACR crash while loading."""

import struct

import numpy as np

from stagegen.build.hlod import _bounds_offsets, _extent_only_offsets

LO, HI = np.array([-2349.7, -6043.9, -309.2]), np.array([2349.7, 6043.9, 309.2])
EXT = (HI - LO) / 2
R = float(np.linalg.norm(EXT)) - 0.3  # farthest vertex: a bit inside the box corner


def _export(origin_bytes: bytes) -> bytes:
    """header (21 bytes) | 24 bytes of other data | extent+radius (property,
    origin left out) | filler | full FBoxSphereBounds at 165 | rest."""
    b = bytearray(b"\x03\x04\x15\x03" + bytes(17))
    b += origin_bytes
    b += struct.pack("<4d", *EXT, R)
    b += bytes(165 - len(b))
    b += struct.pack("<7d", 0.0, 0.0, 0.0, *EXT, R)
    b += bytes(300 - len(b))
    return bytes(b)


def test_origin_left_out_is_not_taken_for_one():
    # property data that reads as tiny doubles (seen on Hafren North tile 0409)
    junk = bytes.fromhex("000000000000020000000000000080") + bytes.fromhex("0d3a0134998b4834998b48")[:9]
    b = _export(junk)
    full = _bounds_offsets(b, LO, HI, len(b))
    assert full == [165]
    assert _extent_only_offsets(b, LO, HI, len(b), full) == [45]


def test_float_noise_in_a_real_origin_counts():
    b = bytearray(_export(bytes(24)))
    struct.pack_into("<3d", b, 165, 2.5e-6, -1.0e-7, 0.0)
    full = _bounds_offsets(bytes(b), LO, HI, len(b))
    assert 165 in full


def test_extent_only_never_inside_a_whole_struct():
    b = _export(bytes(24))  # here 21 is a whole struct with origin 0
    full = _bounds_offsets(b, LO, HI, len(b))
    assert full == [21, 165]
    assert _extent_only_offsets(b, LO, HI, len(b), full) == []
