# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Share codes (synthetic)."""

from __future__ import annotations

import numpy as np
import pytest

from stagegen.sharecode import (
    LegacyShareCode,
    ShareCodeError,
    decode,
    encode,
    fingerprint,
    foliage_flags,
    to_sequence,
)

PIECES = [(0, 318, False), (1563, 2805, False), (1563, 2805, True), (5322, 5519, False)]


def test_roundtrip():
    code = encode("WalesS4HafrenSouth", PIECES, "FGL", "a3f1")
    assert code.startswith("R2:WalesS4HafrenSouth:0-318,1563-2805,1563-2805r,5322-5519:FGL:a3f1:")
    sc = decode(code)
    assert sc.level == "WalesS4HafrenSouth" and list(sc.pieces) == PIECES
    assert (sc.forest, sc.grass, sc.foliage_tool) == (True, True, True)


def test_pasting_whitespace_and_case_is_tolerated():
    code = encode("GreeceS3Elatia", PIECES[:2], foliage_flags(True, False, True), "00ff")
    assert decode("  " + code[:20] + "\n" + code[20:].replace(code[-2:], code[-2:].lower())).pieces == tuple(PIECES[:2])


@pytest.mark.parametrize("typo", [("1563", "1536"), ("FGL", "F-L"), ("Wales", "Welsh")])
def test_typos_are_caught(typo):
    code = encode("WalesS4HafrenSouth", PIECES, "FGL", "a3f1")
    with pytest.raises(ShareCodeError, match="typo"):
        decode(code.replace(*typo, 1))


def test_legacy_codes_get_a_clear_message():
    with pytest.raises(LegacyShareCode, match="0.1.x"):
        decode("WalesS4HafrenSouth/4500/1/FGL")


@pytest.mark.parametrize("bad", ["hello", "R2:x:0-1:FGL"])
def test_unusable_codes(bad):
    with pytest.raises(ShareCodeError):
        decode(bad)


def test_mixed_roundtrip():
    code = encode("WalesS4HafrenSouth", PIECES[:3], "FG-", "a3f1", ["GreeceS3Elatia"], ["b2c4"], piece_src=[0, 1, 0])
    assert code.startswith("R3:WalesS4HafrenSouth+GreeceS3Elatia:0-318,1@1563-2805,1563-2805r:FG-:a3f1.b2c4:")
    sc = decode(code)
    assert sc.level == "WalesS4HafrenSouth" and sc.mix == ("GreeceS3Elatia",)
    assert sc.mix_fingerprints == ("b2c4",) and [sc.src_of(i) for i in range(3)] == [0, 1, 0]
    assert list(sc.pieces) == PIECES[:3]
    # single-level stages keep their R2 codes
    assert decode(encode("WalesS4HafrenSouth", PIECES, "FGL", "a3f1")).mix == ()


@pytest.mark.parametrize(
    "bad",
    [
        "R3:A:0-1:FGL:0000",  # one level only
        "R3:A+B:0-1,2@0-1:FGL:0000.1111",  # no third level
        "R2:A:1@0-1:FGL:0000",  # level tags only in R3
        "R3:A+B:0-1:FGL:0000",  # a fingerprint missing
    ],
)
def test_bad_mixed_codes(bad):
    from stagegen.sharecode import _checksum

    with pytest.raises(ShareCodeError):
        decode(f"{bad}:{_checksum(bad)}")


def test_mixed_snapping_uses_each_levels_own_cuts():
    from stagegen.sharecode import to_mixed_sequence

    # joined cuts: host 0..2 (0, 300, 900 m), other level 3..5 (its 0, 400, 800 m at offset 1000)
    st = [0.0, 300.0, 900.0, 1000.0, 1400.0, 1800.0]
    sc = decode(encode("A", [(0, 300, False), (400, 800, True)], "FGL", "0000", ["B"], ["1111"], [0, 1]))
    assert to_mixed_sequence(sc, st, [0, 0, 0, 1, 1, 1], [0, 3], [0.0, 1000.0]) == [(0, 1, False), (4, 5, True)]


def test_snapping_to_cuts():
    cuts = [0.0, 318.4, 702.0, 1563.2, 2804.6, 5321.7, 5519.2]
    assert to_sequence(PIECES, cuts) == [(0, 1, False), (3, 4, False), (3, 4, True), (5, 6, False)]
    with pytest.raises(ShareCodeError, match="no piece boundary near 1000"):
        to_sequence([(0, 1000, False)], cuts)


def test_fingerprint_notices_changed_stage_data():
    pts = np.c_[np.arange(100.0) * 2, np.zeros(100), np.linspace(300, 320, 100)]
    fp = fingerprint(pts)
    assert len(fp) == 4 and fingerprint(pts.copy()) == fp
    moved = pts.copy()
    moved[50, 2] += 0.5
    assert fingerprint(moved) != fp


def test_fingerprint_prefers_the_raw_source_data():
    from stagegen.model import SourceStage

    pts = np.c_[np.arange(100.0) * 2, np.zeros(100), np.zeros(100)]
    a = SourceStage("X", "x", "gravel", pts, np.full(100, 7.0), source_id="beef0123")
    b = SourceStage("X", "x", "gravel", pts + 0.3, np.full(100, 7.0), source_id="beef0123")
    assert fingerprint(a) == fingerprint(b) == "beef"  # resampled differently, same game data


@pytest.mark.game
def test_real_stage_fingerprint_comes_from_game_data(hafren):
    st = hafren["ws"].stage
    assert len(st.source_id) == 40 and fingerprint(st) == st.source_id[:4]
