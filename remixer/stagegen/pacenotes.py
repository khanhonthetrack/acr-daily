# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-FileCopyrightText: 2026 iceone88
# SPDX-License-Identifier: GPL-3.0-or-later AND MIT

"""Pacenote generation from centreline geometry.

Used for connectors, reversed segments, and to fake 'original' notes for test
stages. The scale is a common 1-6 (6 = fastest) system keyed on minimum radius.
Real ACR notes should be carried over wherever a segment is used forwards;
see Segment.pacenotes().
"""

from __future__ import annotations

import numpy as np

from .geometry import arclength, curvature, grade, smooth
from .model import Pacenote

# (max radius in m, call)
SCALE = [(15, "hairpin"), (25, "1"), (40, "2"), (60, "3"), (90, "4"), (140, "5"), (250, "6")]
CORNER_K = 1 / 250  # anything tighter than R250 is a corner
CUE_LEAD = 40.0  # trigger the call this far before the corner starts
# distance calls the co-driver has (tokens Dist40 ... Dist350 in the game's tables)
DISTS = (40, 50, 60, 70, 80, 90, 100, 130, 150, 170, 200, 250, 300, 350)


def _call(radius: float) -> str:
    for r, name in SCALE:
        if radius <= r:
            return name
    return "6"


def generate(points: np.ndarray, step: float | None = None) -> list[Pacenote]:
    """Generate calls against the polyline's measured XY arclength.

    ``step`` remains accepted for compatibility, but is deliberately not used
    to reconstruct stations: resampled endpoints and exact tile cuts can have
    fractional intervals.
    """
    station = arclength(points)
    k = curvature(points, station, window=9)
    n = len(k)

    def runs(mask):
        i = 0
        while i < n:
            if not mask[i]:
                i += 1
                continue
            j = i
            while j + 1 < n and mask[j + 1]:
                j += 1
            yield i, j
            i = j + 1

    # crests (grade dropping fast) and dips (rising fast): vertical curvature
    g = smooth(grade(points, station, 9), 9)
    vc = np.gradient(g, station) if len(g) > 1 else np.zeros_like(g)
    crests = [(float(station[i]), float(station[j])) for i, j in runs(vc < -0.0025)]
    dips = [(float(station[i]), float(station[j])) for i, j in runs(vc > 0.004)]

    def hits(spans, a, b):
        return any(s0 <= b and s1 >= a for s0, s1 in spans)

    corners: list[tuple[float, float, list[str]]] = []  # (start_s, end_s, tokens)
    corner = np.abs(k) > CORNER_K
    i = 0
    while i < n:
        if not corner[i]:
            i += 1
            continue
        j = i
        while j + 1 < n and corner[j + 1] and np.sign(k[j + 1]) == np.sign(k[i]):
            j += 1
        s0, s1 = float(station[i]), float(station[j])
        L = s1 - s0
        if L >= 8.0:
            ak = np.abs(k[i : j + 1])
            side = "Right" if k[i] > 0 else "Left"
            call = _call(1 / ak.max())
            toks = [f"{side}HP" if call == "hairpin" else f"{side}{call}"]
            if L > 160:
                toks.append("VeryLong")
            elif L > 80:
                toks.append("Long")
            elif L < 25:
                toks.append("Short")
            if hits(crests, s0, s1):
                toks.append("OverCrest")
            if len(ak) >= 6 and L >= 40:  # radius changing through the corner
                third = len(ak) // 3
                a_, b_ = ak[:third].max(), ak[-third:].max()
                if b_ > 1.6 * a_:
                    toks.append("Tightens")
                elif a_ > 1.6 * b_:
                    toks.append("Opens")
            corners.append((s0, s1, toks))
        i = j + 1

    out: list[Pacenote] = []
    prev_end = None
    for s0, s1, toks in corners:
        gap = None if prev_end is None else s0 - prev_end
        slow = toks[0].endswith(("HP", "1", "2"))
        if gap is not None and gap < 15:
            toks = ["And"] + toks
        elif gap is not None and gap < 40:
            toks = ["Into"] + toks
        elif slow and prev_end is not None and gap >= 150:
            toks = ["Caution"] + toks  # a slow corner after a fast run
        out.append(Pacenote(max(0.0, s0 - CUE_LEAD), " ".join(toks), "generated"))
        prev_end = s1
    # the distance to the next corner, called after a corner (the game's own
    # notes: a row of its own, Dist40 ... Dist350)
    for (_, s1, _t), (s0n, _e, _t2) in zip(corners, corners[1:]):
        gap = s0n - s1
        if gap >= 40:
            d = max(x for x in DISTS if x <= gap)
            out.append(Pacenote(max(0.0, s1 - CUE_LEAD + 5.0), f"Dist{d}", "generated"))
    # crests and dips on the straights (in a corner they're part of its call)
    for spans, word in ((crests, "OverCrest"), (dips, "Dip")):
        for a, b in spans:
            if any(s0 - 10 <= b and s1 + 10 >= a for s0, s1, _ in corners):
                continue
            out.append(Pacenote(max(0.0, (a + b) / 2 - CUE_LEAD), word, "generated"))
    return sorted(out, key=lambda p: p.s)
