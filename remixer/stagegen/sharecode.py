# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Share codes: the built stage itself, not the settings that found it.

    R2:WalesS4HafrenSouth:0-318,1563-2805,1563-2805r,5322-5519:FGL:a3f1:K7
    |  |                  |                                    |   |    checksum
    |  |                  |                                    |   source fingerprint
    |  |                  |                                    foliage (Forest, Grass, foLiage tool; - = off)
    |  |                  pieces: metres along the source route, r = driven backwards
    |  source level
    format version

Mixed stages (pieces from several levels, R3) list every level and tag each
piece with its level's index (none = the host's, the first), metres along
that level's own route; one fingerprint per level:

    R3:WalesS4HafrenSouth+GreeceS3Elatia:0-318,1@200-900r,1563-2805:FGL:a3f1.b2c4:K7

A seed only says how to search; any change to the search gives another stage.
A code lists the pieces by distance along the original route instead, so it
rebuilds the same stage with later versions, and is snapped to the nearest
tile cut when loaded (robust to cut numbering). The fingerprint notices when a
game update changed the source stage; the checksum catches typos.
"""

from __future__ import annotations

import hashlib
import zlib
from dataclasses import dataclass

import numpy as np

VERSION = "R2"
VERSION_MIXED = "R3"
_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # base32 without 0/O, 1/I
SNAP_TOLERANCE_M = 10.0


class ShareCodeError(ValueError):
    """A code that can't be used (with a message for the player)."""


class LegacyShareCode(ShareCodeError):
    """A code from v0.1.x (Stage/Length/Seed/Foliage...)."""


@dataclass(frozen=True)
class ShareCode:
    level: str
    pieces: tuple[tuple[int, int, bool], ...]  # (start m, end m, reversed), start < end
    foliage: str  # e.g. "FGL", "F-L"
    fingerprint: str
    mix: tuple[str, ...] = ()  # the other levels of a mixed stage (R3)
    mix_fingerprints: tuple[str, ...] = ()
    piece_src: tuple[int, ...] = ()  # per piece: 0 = level, k = mix[k-1] (empty: all 0)

    def src_of(self, i: int) -> int:
        return self.piece_src[i] if self.piece_src else 0

    @property
    def forest(self) -> bool:
        return self.foliage[0] == "F"

    @property
    def grass(self) -> bool:
        return self.foliage[1] == "G"

    @property
    def foliage_tool(self) -> bool:
        return self.foliage[2] == "L"


def fingerprint(source) -> str:
    """4 hex digits identifying the source route: from the stage's raw game
    data (`SourceStage.source_id`: its spline control points) when it has
    some, so that changes to how routes are sampled don't change it; else
    from the centreline points (decimetre precision; synthetic stages)."""
    sid = getattr(source, "source_id", "")
    if sid:
        return sid[:4]
    points = getattr(source, "points", source)
    q = np.round(np.asarray(points, dtype=np.float64)[:, :3] * 10.0).astype(np.int64)
    return hashlib.sha1(q.tobytes()).hexdigest()[:4]


def _checksum(body: str) -> str:
    c = zlib.crc32(body.encode("ascii"))
    return _ALPHABET[c & 31] + _ALPHABET[(c >> 5) & 31]


def foliage_flags(forest: bool, grass: bool, foliage_tool: bool) -> str:
    return ("F" if forest else "-") + ("G" if grass else "-") + ("L" if foliage_tool else "-")


def encode(level: str, pieces, foliage: str, fp: str, mix=(), mix_fps=(), piece_src=None) -> str:
    """pieces: iterable of (start m, end m, reversed) along the source route.
    Mixed stages: mix = the other levels, mix_fps their fingerprints,
    piece_src[i] = 0 for the host, k for mix[k-1] (metres along that level)."""
    pieces = list(pieces)
    src = list(piece_src) if piece_src is not None else [0] * len(pieces)
    if len(src) != len(pieces) or any(not 0 <= k <= len(mix) for k in src):
        raise ValueError("piece sources don't match the levels")
    if len(mix_fps) != len(mix):
        raise ValueError("one fingerprint per mixed level")
    toks = []
    for (a, b, rev), k in zip(pieces, src):
        a, b = int(round(a)), int(round(b))
        if not 0 <= a < b:
            raise ValueError(f"bad piece {a}-{b}")
        toks.append(f"{f'{k}@' if k else ''}{a}-{b}{'r' if rev else ''}")
    if not toks:
        raise ValueError("a stage needs at least one piece")
    if mix:
        levels, fps = "+".join([level, *mix]), ".".join([fp, *mix_fps])
        body = f"{VERSION_MIXED}:{levels}:{','.join(toks)}:{foliage}:{fps}"
    else:
        body = f"{VERSION}:{level}:{','.join(toks)}:{foliage}:{fp}"
    return f"{body}:{_checksum(body)}"


def decode(code: str) -> ShareCode:
    code = "".join(code.split())  # spaces/line breaks from pasting
    if not code.upper().startswith("R"):
        if "/" in code:
            raise LegacyShareCode(
                "this is a code from ACR Remixer 0.1.x; those describe the search settings, "
                "and newer versions find a different stage with them"
            )
        raise ShareCodeError("not a share code (they start with R2:)")
    parts = code.split(":")
    ver = parts[0].upper()
    if ver not in (VERSION, VERSION_MIXED):
        raise ShareCodeError(
            f"share code version {parts[0]} is not supported by this version (expects {VERSION} or {VERSION_MIXED})"
        )
    if len(parts) != 6:
        raise ShareCodeError(f"incomplete share code (expected {ver}:stage:pieces:foliage:fingerprint:check)")
    _, levels, toks, foliage, fps, check = parts
    if _checksum(":".join(parts[:5])) != check.upper():
        raise ShareCodeError("the share code has a typo (checksum doesn't match)")
    if len(foliage) != 3 or any(c not in ok for c, ok in zip(foliage, ("F-", "G-", "L-"))):
        raise ShareCodeError(f"bad foliage flags {foliage!r}")
    names, fpl = levels.split("+"), fps.split(".")
    if ver == VERSION and (len(names) != 1 or len(fpl) != 1):
        raise ShareCodeError("an R2 share code names one stage")
    if ver == VERSION_MIXED and (len(names) < 2 or len(fpl) != len(names) or not all(names)):
        raise ShareCodeError("a mixed (R3) share code names every stage and one fingerprint each")
    pieces, src = [], []
    for tok in toks.split(","):
        k, at, rest = tok.rpartition("@")
        if at and not (ver == VERSION_MIXED and k.isdigit() and 0 < int(k) < len(names)):
            raise ShareCodeError(f"bad piece {tok!r}")
        rev = rest.endswith("r")
        a, sep, b = rest.rstrip("r").partition("-")
        if not (sep and a.isdigit() and b.isdigit() and int(a) < int(b)):
            raise ShareCodeError(f"bad piece {tok!r}")
        pieces.append((int(a), int(b), rev))
        src.append(int(k) if at else 0)
    return ShareCode(
        names[0],
        tuple(pieces),
        foliage,
        fpl[0].lower(),
        tuple(names[1:]),
        tuple(f.lower() for f in fpl[1:]),
        tuple(src) if ver == VERSION_MIXED else (),
    )


def to_sequence(pieces, cut_stations, tolerance: float = SNAP_TOLERANCE_M) -> list[tuple[int, int, bool]]:
    """Snap pieces (metres) to the nearest cut indices: [(a, b, reversed)]."""
    s = np.asarray(cut_stations, dtype=np.float64)
    out = []
    for a_m, b_m, rev in pieces:
        idx = []
        for m in (a_m, b_m):
            i = int(np.argmin(np.abs(s - m)))
            if abs(s[i] - m) > tolerance:
                raise ShareCodeError(
                    f"no piece boundary near {m} m on this stage (nearest {s[i]:.0f} m); "
                    "the stage data or version differs from where the code was made"
                )
            idx.append(i)
        if idx[0] >= idx[1]:
            raise ShareCodeError(f"piece {a_m}-{b_m} m collapses on this stage")
        out.append((idx[0], idx[1], rev))
    return out


def to_mixed_sequence(code: ShareCode, cut_stations, cut_src, cut_off, s_off, tolerance: float = SNAP_TOLERANCE_M):
    """Snap a mixed code's pieces to the joined cut indices of a Mix (its
    levels in the code's order): [(a, b, reversed)]."""
    s = np.asarray(cut_stations, dtype=np.float64)
    src = np.asarray(cut_src)
    out = []
    for i, (a_m, b_m, rev) in enumerate(code.pieces):
        k = code.src_of(i)
        mine = np.flatnonzero(src == k)
        (x, y, r) = to_sequence([(a_m, b_m, rev)], s[mine] - s_off[k], tolerance)[0]
        out.append((int(mine[x]), int(mine[y]), r))
    return out


def from_states(level: str, states, cuts, foliage: str, fp: str, mix=None, mix_fps=()) -> str:
    """The code of a built layout (states in driving order, as the search
    returns them). mix: the Mix of a mixed stage (pieces in metres along their
    own level's route)."""
    if mix is None:
        pieces = [(cuts[s.rng.a].s, cuts[s.rng.b].s, bool(s.piece.reversed)) for s in states]
        return encode(level, pieces, foliage, fp)
    pieces, src = [], []
    for s in states:
        k = mix.cut_src[s.rng.a]
        pieces.append((cuts[s.rng.a].s - mix.s_off[k], cuts[s.rng.b].s - mix.s_off[k], bool(s.piece.reversed)))
        src.append(k)
    others = [ws.stage.name for ws in mix.sources[1:]]
    return encode(level, pieces, foliage, fp, others, mix_fps, src)
