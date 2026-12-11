# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

import struct

import pytest

from stagegen.build.matinst import set_scalar


def test_set_scalar_changes_the_parameter_and_its_cached_copies():
    names = ["EnableMaterial2", "MasksA (T2d)", "TileSize(meters) (S)", "Other (S)"]
    param = struct.pack("<ii", 2, 0) + b"\x02" + b"\xff\xff\xff\xff" + struct.pack("<f", 350.0)
    other = struct.pack("<ii", 3, 0) + b"\x02" + b"\xff\xff\xff\xff" + struct.pack("<f", 10.0)
    table = (600.0, 10.0, 2.0, 1.0, 350.0, 1.5, 8192.0, 25000.0)
    cache = struct.pack("<8f", *table)
    b = b"\x00" * 7 + param + other + cache
    nb, old, n = set_scalar(b, names, "TileSize(meters)", 1e6)
    assert old == 350.0 and n == 2
    assert len(nb) == len(b)
    assert struct.unpack_from("<f", nb, 7 + 13)[0] == 1e6
    assert struct.unpack_from("<8f", nb, len(b) - 32) == (600.0, 10.0, 2.0, 1.0, 1e6, 1.5, 8192.0, 25000.0)
    with pytest.raises(KeyError):
        set_scalar(b, names, "Missing", 1.0)


def test_set_scalar_leaves_integer_data_with_the_same_bits_alone():
    # 2048.0 is 00 00 00 45: an index 0x45 followed by zeros in integer tables
    names = ["TileSize(meters) (S)"]
    param = struct.pack("<ii", 0, 0) + b"\x02" + b"\xff\xff\xff\xff" + struct.pack("<f", 2048.0)
    ints = struct.pack("<8i", 0x1C2, 9, 0x44, 1, 0x1CB, 9 << 24, 0x45 << 24, 1)
    b = param + ints
    nb, old, n = set_scalar(b, names, "TileSize(meters)", -1e6)
    assert old == 2048.0 and n == 1
    assert nb[len(param) :] == ints
    assert struct.unpack_from("<f", nb, 13)[0] == -1e6
