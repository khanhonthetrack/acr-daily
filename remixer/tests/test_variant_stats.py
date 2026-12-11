# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Stage menu numbers in a variant row: length (km) and elevation range (synthetic)."""

from __future__ import annotations

import struct

from stagegen.build.tables import set_variant_stats


def test_length_and_elevation_are_rewritten_in_place():
    row = bytearray(b"\x00" * 40 + struct.pack("<f", 3.0) + b"\x01" * 6)  # an int-ish float first
    k = len(row)
    row += struct.pack("<f", 4.8) + struct.pack("<2d", 345.0, 410.0) + struct.pack("<f", 4.5) + b"\x00" * 16
    assert set_variant_stats(row, 5.24, 356.4, 498.9)
    assert abs(struct.unpack_from("<f", row, k)[0] - 5.24) < 1e-6
    assert struct.unpack_from("<2d", row, k + 4) == (356.0, 499.0)
    assert struct.unpack_from("<f", row, k + 20)[0] == 4.5  # road width untouched


def test_no_numbers_no_change():
    row = bytearray(64)
    assert not set_variant_stats(row, 5.0, 100, 200)
    assert row == bytearray(64)
