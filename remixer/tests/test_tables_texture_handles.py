# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""A stage's own pictures: the DT_TracksTextures rows its template row names are found through the row's row handles
only (ACR DAILY, 14 Dec 2026, issue #140: 8 bytes of a row's data that read as the index of a name an earlier stage
added were taken for one of its pictures, "renamed" in the copy, and the copied row broken: the game crashed as it
started)."""

import struct
from types import SimpleNamespace

from stagegen.build.tables import _texture_refs, _texture_rows

NAMES = ["None", "TracksTextures", "TracksVariants", "BolleneTrack", "BolleneBackground", "BolleneFullForward_VariantMap",
         "BolleneFullForward_Elevation", "SGN10BAC40CSaverneTrack", "SGN10BAC40CSaverneFullForward_VariantMap",
         "SGN10BAC40CSaverneFullForward_Elevation"]
TX = SimpleNamespace(rows=[[n, b""] for n in NAMES[3:]])


def fname(name):
    return struct.pack("<ii", NAMES.index(name), 0)


def handle(row):
    return b"\x00\x05" + fname("TracksTextures") + fname(row)


def tab():
    return SimpleNamespace(names=list(NAMES))


def test_a_track_rows_picture_is_its_handles_not_bytes_that_read_as_a_name():
    # (the game's Bollene row: 0b 01 00 00 00 00 00 00 in its data, the index of SGN10BAC40CSaverneTrack then)
    data = b"\x01\x02" + fname("SGN10BAC40CSaverneTrack") + b"\x00\x00"
    row = data + struct.pack("<i", 2) + handle("BolleneTrack") + handle("BolleneBackground") + b"\x29\x00"
    assert _texture_refs(tab(), TX, row) == ["BolleneTrack", "BolleneBackground"]


def test_a_variant_rows_route_map_is_its_handle():
    decoy = fname("SGN10BAC40CSaverneFullForward_VariantMap")          # (bytes of its data, before its own handles)
    row = b"\x07" + decoy + struct.pack("<i", 2) + handle("BolleneFullForward_VariantMap") + \
        handle("BolleneFullForward_Elevation")
    assert _texture_rows(tab(), TX, row) == ("BolleneFullForward_VariantMap", "BolleneFullForward_Elevation")


def test_a_handle_into_another_table_or_past_the_names_is_none():
    other = b"\x00\x05" + fname("TracksVariants") + fname("BolleneTrack")
    past = b"\x00\x05" + fname("TracksTextures") + struct.pack("<ii", 999, 0)
    assert _texture_refs(tab(), TX, other + past) == []
    assert _texture_refs(SimpleNamespace(names=["None", "BolleneTrack"]), TX, struct.pack("<ii", 1, 0)) == []
