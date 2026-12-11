# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The stage menu's route map and elevation profile of a generated stage.

The game shows, per stage variant, two pictures from DT_TracksTextures: the
route seen from above (…_VariantMap, 800×800) and its elevation profile
(…_Elevation, 306×142), a thick red line on transparent ground, with an open
circle and arrow at the start and a filled dot and chequered flag at the
finish. A generated stage copied the original variant's rows and so showed
the original route. These are drawn from the new route in the same style and
written as textures: copies of two uncompressed originals (B8G8R8A8) whose
pixels are replaced, under the stage's own package path.
"""

from __future__ import annotations

import numpy as np

RED = (220, 26, 22, 255)
# uncompressed originals used as templates (size, format and header are kept)
MAP_TEMPLATE = "acr/Content/Data/UITextures/Tracks/Tracks/Wales/HafrenNorth/T_HafrenNorthFullForward.uasset"
ELEV_TEMPLATE = "acr/Content/Data/UITextures/Tracks/Tracks/Wales/T_HafrenSouthAltimetry.uasset"
MAP_SIZE = (800, 800)
ELEV_SIZE = (306, 142)


def _supersampled(size, draw, ss: int = 3):
    """Draw at ss× size on transparent ground and scale down (smooth edges)."""
    from PIL import Image, ImageDraw

    w, h = size
    im = Image.new("RGBA", (w * ss, h * ss), (0, 0, 0, 0))
    draw(ImageDraw.Draw(im), ss)
    return im.resize((w, h), Image.LANCZOS)


def simplify(P: np.ndarray, tol: float) -> np.ndarray:
    """Douglas-Peucker: the points of a polyline (N,2) needed to stay within
    tol of it (a thick line through thousands of points looks ragged)."""
    keep = np.zeros(len(P), bool)
    keep[[0, -1]] = True
    stack = [(0, len(P) - 1)]
    while stack:
        a, b = stack.pop()
        if b <= a + 1:
            continue
        d = P[b] - P[a]
        L = np.linalg.norm(d)
        Q = P[a + 1 : b] - P[a]
        dist = np.abs(Q[:, 0] * d[1] - Q[:, 1] * d[0]) / L if L > 0 else np.linalg.norm(Q, axis=1)
        k = int(np.argmax(dist))
        if dist[k] > tol:
            m = a + 1 + k
            keep[m] = True
            stack += [(a, m), (m, b)]
    return P[keep]


def _round_line(d, pts, width, fill):
    """A thick polyline with round joints and ends."""
    d.line(pts, fill=fill, width=width)
    r = width / 2
    for x, y in pts:
        d.ellipse((x - r, y - r, x + r, y + r), fill=fill)


def route_map(xy: np.ndarray, size=MAP_SIZE, margin: float = 0.1):
    """Route seen from above (xy (N,2) metres, start first), north up as in
    the game's maps: PIL RGBA image."""
    P = np.asarray(xy, float)[:, :2]
    w, h = size
    lo, hi = P.min(0), P.max(0)
    span = max(hi[0] - lo[0], hi[1] - lo[1], 1.0)
    s = (1 - 2 * margin) * min(w, h) / span
    c = (lo + hi) / 2

    def px(Q, ss):
        Q = np.atleast_2d(Q)
        return [((x - c[0]) * s * ss + w * ss / 2, (c[1] - y) * s * ss + h * ss / 2) for x, y in Q]  # y up

    # the points needed to stay within about a pixel of the route
    Ps = simplify(P, 1.0 / s)

    def draw(d, ss):
        _round_line(d, px(Ps, ss), 8 * ss, RED)
        (sx, sy), (fx, fy) = px(P[0], ss)[0], px(P[-1], ss)[0]
        r = 9 * ss
        d.ellipse((sx - r, sy - r, sx + r, sy + r), fill=(255, 255, 255, 255), outline=RED, width=3 * ss)  # start
        d.ellipse((fx - r, fy - r, fx + r, fy + r), fill=RED)  # finish
        # chequered flag below the finish dot
        q = 6 * ss
        x0, y0 = fx - 2 * q, fy + r + 2 * ss
        for i in range(4):
            for j in range(3):
                if (i + j) % 2 == 0:
                    d.rectangle(
                        (x0 + i * q, y0 + j * q, x0 + (i + 1) * q - 1, y0 + (j + 1) * q - 1), fill=(0, 0, 0, 255)
                    )
        # arrow just before the start, pointing along the route (image y is down)
        k = min(len(P) - 1, max(1, len(P) // 100))
        t = P[k] - P[0]
        t = t / (np.linalg.norm(t) or 1.0)
        dirv = np.array([t[0], -t[1]])
        nrm = np.array([-dirv[1], dirv[0]])
        a = np.array([sx, sy]) - dirv * 28 * ss
        tip, b1, b2 = a + dirv * 12 * ss, a - dirv * 8 * ss + nrm * 8 * ss, a - dirv * 8 * ss - nrm * 8 * ss
        d.polygon([tuple(tip), tuple(b1), tuple(b2)], fill=(255, 255, 255, 255), outline=(0, 0, 0, 255))

    return _supersampled((w, h), draw)


def elevation_profile(s: np.ndarray, z: np.ndarray, size=ELEV_SIZE, pad: int = 6):
    """Height along the route (s, z in metres): PIL RGBA image."""
    w, h = size
    s, z = np.asarray(s, float), np.asarray(z, float)
    zr = max(z.max() - z.min(), 20.0)  # flat stages stay flat-ish
    z0 = (z.max() + z.min()) / 2 - zr / 2
    X0 = pad + (s - s[0]) / max(s[-1] - s[0], 1.0) * (w - 2 * pad)
    Y0 = (h - pad) - (z - z0) / zr * (h - 2 * pad)
    Q = simplify(np.c_[X0, Y0], 0.7)  # in pixels

    def draw(d, ss):
        _round_line(d, [(x * ss, y * ss) for x, y in Q], 5 * ss, RED)

    return _supersampled((w, h), draw)


def texture_package(fs, template: str, image, folder: str) -> tuple[str, bytes]:
    """A copy of an uncompressed (B8G8R8A8) texture package with the image's
    pixels, moved to `folder` (/Game/...) under its own asset name (renaming
    the asset would change its public export hash): (new package name, data).
    The pixels are the last w*h*4 bytes before the mip's size (x, y, z) and
    a 12-byte trailer."""
    import struct

    from ..extract.zen import Package
    from .rename import rename_package
    from .zen_write import rewrite_package

    pk = Package(fs.read(template))
    b = bytearray(pk.export_bytes(pk.exports[0]))
    w, h = image.size
    if struct.unpack_from("<3i", b, len(b) - 24) != (w, h, 1):
        raise ValueError(f"{template}: not a {w}x{h} texture laid out as expected")
    n = w * h * 4
    a = np.asarray(image.convert("RGBA"), np.uint8)[:, :, [2, 1, 0, 3]]  # BGRA
    b[len(b) - 24 - n : len(b) - 24] = a.tobytes()
    old = "/Game/" + template[len("acr/Content/") :].rsplit(".", 1)[0]
    new_pkg = folder.rstrip("/") + "/" + old.rsplit("/", 1)[1]
    data = rewrite_package(pk, {0: bytes(b)})
    return new_pkg, rename_package(data, lambda s_: new_pkg if s_ == old else s_)
