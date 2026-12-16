# SPDX-FileCopyrightText: 2026 ACR DAILY
# SPDX-License-Identifier: GPL-3.0-or-later

"""What the player sees of a built stage, checked without the game (ACR DAILY 16 Dec 2026).

The drive check (drivecheck.py) probes the collision only: a stage passed it with grass drawn over its road, objects in
the air and holes to look through. This reads the finished container as the game does (every mesh component of every
cell, where it stands, the ground meshes' own triangles) and reports, along the route:

- road: what is drawn on top at the route line and 1.5 m either side: a road mesh, or ground (grass over the road);
- over: ground drawn above the car's road (the car under a sheet of ground), and gaps with no ground at all;
- floating: objects and instances standing higher over the drawn ground than in the original level, measured at the
  same component of the same cell: what hangs in the original (a banner between trees) is no fault.
"""

from __future__ import annotations

import collections
import os
import re
import struct

import numpy as np
from scipy.spatial import cKDTree

from ..extract.iostore import Container
from ..extract.unversioned import Reader
from ..extract.zen import Package
from ..geometry import arclength, resample
from .drivecheck import Collision, _fmt_runs, _runs, load_build, probe
from .foliage import find_instances
from .level import decode_components, learn_rules
from .mesh_clip import find_lods, mesh_export_index

GROUND_RE = re.compile(r"/GeneratedSplits/|/MeshesTerrain/")
ROAD_RE = re.compile(r"Track\d{4}_Road_")
NEAR_M = 70.0  # things this close to the route are looked at
FLOAT_M = 0.35  # this much higher over the ground than in the original = floating
OWNERS_SKIP = re.compile(r"Sky|Weather|Fog|Cloud|Atmos|PostProcess|RaceSector|SplinesActor|PlayerStart|ReplayCam|Trigger|Camera|"
                         r"TargetPoint|WorldSettings|Volume|HLOD|Treeline|RespawnPlanes|Light|Sound|Audio|Ambient")


def _ue_rot(rot):
    from .wp import _ue_rot as f

    return f(rot)


class World:
    """One level's drawn world: read(path) -> package bytes, its level packages, its components."""

    def __init__(self, read, has, paths, rules=None):
        self.read, self.has, self.paths = read, has, paths
        self.pk = {p: Package(read(p)) for p in paths}
        self.rules = rules or learn_rules(self.pk.values())
        self.smc = {c for c, r in self.rules.items() if r.L == 163}
        self.geo: dict = {}

    def mesh(self, name, lod=0):
        """(vertices m, triangles) of a mesh package at a detail level (its coarsest when it has fewer), None when it
        can't be read."""
        if lod:
            return self._mesh(name, lod)
        if name not in self.geo:
            g = None
            p = "acr/Content/" + name[len("/Game/"):] + ".uasset"
            if self.has(p):
                try:
                    mp = Package(self.read(p))
                    b = mp.export_bytes(mp.exports[mesh_export_index(mp)])
                    lods = find_lods(b)
                    V = np.frombuffer(b, "<f4", 3 * lods[0].n, lods[0].pos_off).reshape(-1, 3).astype(np.float64) / 100
                    off, cnt, w = lods[0].index_bufs[0]
                    T = np.frombuffer(b, "<u4" if w == 4 else "<u2", cnt // w, off).reshape(-1, 3).astype(np.int64)
                    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 0] != T[:, 2])]
                    g = (V, T)
                except Exception:  # noqa: BLE001 (a mesh this reader doesn't know)
                    g = None
            self.geo[name] = g
        return self.geo[name]

    def _mesh(self, name, lod):
        key = (name, lod)
        if key not in self.geo:
            from .synthground import lod_tris

            self.geo[key] = None
            p = "acr/Content/" + name[len("/Game/"):] + ".uasset"
            if self.has(p):
                try:
                    mp = Package(self.read(p))
                    b = mp.export_bytes(mp.exports[mesh_export_index(mp)])
                    g = lod_tris(b, min(lod, len(find_lods(b)) - 1))
                    self.geo[key] = None if g is None else (g[0] / 100, g[1])
                except Exception:  # noqa: BLE001
                    pass
        return self.geo[key]

    def components(self, path):
        """[(export, owner name, loc m, rot, scale, mesh name or '')] of the package's root components and of static
        mesh components hung on them (their own place worked out)."""
        pk = self.pk[path]
        names = [str(x) for x in pk.imported_package_names()]  # (with their numbers: ..._Terrain_1)
        comps = {c.export: c for c in decode_components(pk, self.rules)}
        ex = pk.exports
        mesh_of, parent, roots = {}, {}, {}
        for i, c in comps.items():
            if c.root and c.loc is not None:
                roots.setdefault(c.owner, c)
        # (a part with no place of its own on an actor with a root: at the root; a root at the origin stores no place)
        with_root = set(roots) | {e.outer for e in ex if e.name in ("Root", "DefaultSceneRoot", "SceneComp")}
        for i, e in enumerate(ex):
            if e.class_index not in self.smc:
                continue
            try:
                r = Reader(pk.d, e.data_offset)
                pres, _ = r.header_full()
            except Exception:  # noqa: BLE001
                continue
            mesh_of[i] = ""
            if pres and pres[0] == 4:
                ref = struct.unpack_from("<i", pk.d, r.p)[0]
                if ref < 0 and -ref - 1 < len(pk.imports):
                    v = pk.imports[-ref - 1]
                    k = (v >> 32) & 0x3FFFFFFF
                    if v >> 62 == 2 and k < len(names):
                        mesh_of[i] = names[k]
            if 158 in pres or (i not in comps and ex[i].outer in with_root):
                parent[i] = True
        out = []
        for i in sorted(set(comps) | set(mesh_of)):
            c = comps.get(i)
            own_i = c.owner if c is not None else ex[i].outer
            own = ex[own_i].name if 0 <= own_i < len(ex) else ""
            L = c.loc if c is not None and c.loc is not None else np.zeros(3)
            R = c.rot if c is not None and c.rot is not None else np.zeros(3)
            S = c.scale if c is not None and c.scale is not None else np.ones(3)
            M = _ue_rot(R)
            if (c is not None and not c.root) or i in parent:
                r = roots.get(own_i)
                if r is not None and r.export == i:
                    continue
                # (a root at the origin stores no place: the generated ground's tiles)
                Mr = _ue_rot(r.rot if r is not None else None)
                Sr = r.scale if r is not None and r.scale is not None else np.ones(3)
                L = (L * Sr) @ Mr + (r.loc if r is not None else 0.0)
                M, S = M @ Mr, S * Sr
            out.append((i, own, L / 100, M, S, mesh_of.get(i, "")))
        return out


def _near(box_lo, box_hi, tree, r):
    c, e = (box_lo + box_hi) / 2, (box_hi - box_lo) / 2
    return tree.query(c[:2])[0] <= r + float(np.linalg.norm(e[:2]))


def ground_tris(w: World, tree, r, lod=0):
    """The ground meshes' drawn triangles within r m of the points in tree: (tris (T,3,3), mesh index (T,), names)."""
    tris, idx, names = [], [], []
    for p in w.paths:
        for _i, _own, L, M, S, m in w.comp[p]:
            if not m or not (GROUND_RE.search(m) or re.search(r"Rock(F|f)ace|Cliff|Embank", m)):
                continue
            g = w.mesh(m, lod)
            if g is None or not len(g[1]):
                continue
            V = (g[0] * S) @ M + L
            if not _near(V.min(0), V.max(0), tree, r):
                continue
            T = V[g[1]]
            # (what faces down is not drawn: the game's winding, y mirrored against ours)
            up = (T[:, 1, 0] - T[:, 0, 0]) * (T[:, 2, 1] - T[:, 0, 1]) - (T[:, 1, 1] - T[:, 0, 1]) * (T[:, 2, 0] - T[:, 0, 0])
            T = T[up < 0] if GROUND_RE.search(m) else T
            c = T.mean(1)
            rad = np.linalg.norm(T - c[:, None], axis=2).max(1)
            d, _ = tree.query(c[:, :2], workers=-1)
            k = d <= r + rad
            if k.any():
                tris.append(T[k])
                idx.append(np.full(int(k.sum()), len(names)))
                names.append(m)
    if not tris:
        return np.zeros((0, 3, 3)), np.zeros(0, int), []
    return np.concatenate(tris), np.concatenate(idx), names


def as_collision(tris, idx, names):
    return Collision(tris, idx, np.ones(len(tris)), names, names)


def _foot(w, m, M, S):
    """The lowest points of a mesh, one per half metre cell of its footprint (m, relative to its pivot), or its pivot."""
    g = w.mesh(m) if m else None
    if g is None or not len(g[0]):
        return np.zeros((1, 3))
    V = (g[0] * S) @ M
    ext = np.ptp(V[:, :2], axis=0).max()
    cell = max(0.5, ext / 12)
    k = np.floor(V[:, :2] / cell).astype(np.int64)
    key = (k[:, 0] - k[:, 0].min()) * 100000 + (k[:, 1] - k[:, 1].min())
    o = np.lexsort((V[:, 2], key))
    first = np.r_[True, key[o][1:] != key[o][:-1]]
    F = V[o[first]]
    return F[F[:, 2] <= F[:, 2].min() + 0.5]  # (its feet, not what overhangs)


def _is_thing(own, m):
    if OWNERS_SKIP.search(own) or (m and (GROUND_RE.search(m) or re.search(r"Rock(F|f)ace|Cliff|_BG|BG\d", m))):
        return False
    return not own.startswith(("InstancedFoliageActor", "PCG", "BP_Treelines", "SM_Munster_Terrain"))


def instances(w, path, comps):
    """(N,3) world m, label, scale of the package's instanced components (hidden ones left out)."""
    pk = w.pk[path]
    roots = {}
    ex = pk.exports
    for i, own, L, _M, _S, _m in comps:
        roots.setdefault(ex[i].outer if 0 <= ex[i].outer < len(ex) else -1, L)
    for i, e in enumerate(ex):
        if not e.name.startswith(("HISM_", "ISM_", "FoliageInstancedStaticMesh", "InstancedStaticMesh", "Hierarchical")) \
                and "PCG" not in (ex[e.outer].name if 0 <= e.outer < len(ex) else "") \
                and not (ex[e.outer].name if 0 <= e.outer < len(ex) else "").startswith("InstancedFoliage"):
            continue
        b = pk.export_bytes(e)
        hit = find_instances(b)
        if hit is None:
            continue
        own = ex[e.outer].name if 0 <= e.outer < len(ex) else ""
        M = np.frombuffer(b, "<f8", 16 * hit[1], hit[0]).reshape(-1, 4, 4)
        on = np.abs(M[:, :3, :3]).sum((1, 2)) > 1e-6
        yield i, own, e.name, M[:, 3, :3] / 100 + roots.get(e.outer, np.zeros(3)), on


def audit(build_dir, fs, level, detail=False):
    """-> {'lines': [...], 'road': runs, 'over': runs, 'gaps': runs, 'floating': [...], ...}"""
    utoc = next(f for f in os.listdir(build_dir) if f.endswith(".utoc"))
    c = Container(os.path.join(build_dir, utoc))
    c.keep_open = True
    own = re.match(r"pakchunk99-(.+)_Stagegen_", utoc).group(1)

    def read(p):
        return c.read(p) if p in c.files else fs.read(p)

    def has(p):
        return p in c.files or p in fs.index

    new_paths = [p for p in c.files if p == f"acr/Content/Levels/{own}.umap"
                 or (p.startswith(f"acr/Content/Levels/{own}/_Generated_/") and p.endswith(".umap"))]
    old_of = {p: p.replace(f"/Levels/{own}", f"/Levels/{level}") for p in new_paths}
    W1 = World(read, has, new_paths)
    W0 = World(fs.read, lambda p: p in fs.index, [old_of[p] for p in new_paths if old_of[p] in fs.index], W1.rules)
    for w in (W1, W0):
        w.comp = {p: w.components(p) for p in w.paths}
    _col, routes = load_build(build_dir)
    cl = routes.get("forward", next(iter(routes.values())))
    P = resample(cl, 1.0)
    s = arclength(P)
    tree = cKDTree(P[:, :2])
    t = np.gradient(P[:, :2], axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    n = np.c_[-t[:, 1], t[:, 0]]
    tris, idx, names = ground_tris(W1, tree, NEAR_M + 20)
    col = as_collision(tris, idx, names)
    res = {"lines": [], "own": own, "length": float(s[-1])}
    is_road = np.array([bool(ROAD_RE.search(m)) for m in names] or [False])

    # ---- the road: what is drawn on top
    bad = np.zeros(len(P), bool)
    gap = np.zeros(len(P), bool)
    over = np.zeros(len(P), bool)
    top = {}
    for lat in (-1.5, 0.0, 1.5):
        Q = P[:, :2] + n * lat
        z, ti = probe(col, Q, P[:, 2], above=1.5)
        road = (ti >= 0) & is_road[idx[np.maximum(ti, 0)]]
        top[lat] = (z - P[:, 2], road)
        bad |= (ti >= 0) & ~road
        gap |= (ti < 0) | (z < P[:, 2] - 0.6)
        z2, _ = probe(col, Q, P[:, 2], above=12.0)
        over |= np.isfinite(z2) & (z2 > P[:, 2] + 1.0)
    res["road"] = _runs(s, bad, 3.0)
    res["gaps"] = _runs(s, gap, 3.0)
    res["over"] = _runs(s, over, 3.0)
    say = res["lines"].append
    say(f"GROUND OVER THE ROAD at {_fmt_runs(res['road'], 12)}" if res["road"] else "road: drawn on top all the way")
    if res["gaps"]:
        say(f"ROAD LOW OR MISSING at {_fmt_runs(res['gaps'], 12)}")
    if res["over"]:
        say(f"CAR UNDER THE GROUND at {_fmt_runs(res['over'], 12)}")
    # ---- the real road's verge with the generated ground coming through it (a net of dark triangles)
    rk = is_road[idx] if len(idx) else np.zeros(0, bool)
    cen = tris[rk].mean(1) if rk.any() else np.zeros((0, 3))
    if len(cen):
        dr, jr = tree.query(cen[:, :2], workers=-1)
        k = (dr > 2.0) & (dr < 22.0)
        cen, jr = cen[k], jr[k]
        gr = as_collision(tris[~rk], idx[~rk], names)
        z, _ = probe(gr, cen[:, :2], cen[:, 2], above=0.8)
        through = np.isfinite(z) & (z > cen[:, 2] + 0.01)
        res["net"] = float(through.mean()) if len(cen) else 0.0
        flag = np.bincount(jr[through], minlength=len(P)) > 2
        say(f"verge: the ground through {100 * res['net']:.1f} % of it" + (f", at {_fmt_runs(_runs(s, flag, 4.0), 10)}" if flag.any() else ""))
    # ---- holes beside the road, and walls of ground where two surfaces meet
    hole = []
    for lat in np.r_[-60:-3:4, 4:61:4]:
        z, ti = probe(col, P[:, :2] + n * lat, P[:, 2], above=60.0)
        for a, b in _runs(s, ti < 0, 3.0):
            if b - a >= 1.0:
                hole.append((a, b, float(lat)))
    res["holes"] = hole
    say(f"HOLES BESIDE THE ROAD: {len(hole)}, e.g. " + ", ".join(f"{a:.0f}-{b:.0f} m at {lt:+.0f} m" for a, b, lt in hole[:8])
        if hole else "ground: none missing within 60 m")

    # ---- ledges: the ground beside the road jumps where one mesh ends over another (its underside to be seen)
    lats = np.arange(-60.0, 60.5, 0.5)
    Q = (P[:, None, :2] + n[:, None, :] * lats[None, :, None]).reshape(-1, 2)
    zz, tt = probe(col, Q, np.repeat(P[:, 2], len(lats)), above=60.0)
    zz, mm = zz.reshape(len(P), -1), np.where(tt >= 0, idx[np.maximum(tt, 0)], -1).reshape(len(P), -1)
    jump = np.abs(np.diff(zz, axis=1))
    led_at = (jump > 1.0) & (mm[:, 1:] != mm[:, :-1])
    res["ledges"] = [(a, b) for a, b in _runs(s, led_at.any(1), 2.0)]
    res["ledge_max"] = float(np.nanmax(np.where(led_at, jump, 0.0), initial=0.0))
    if res["ledges"]:
        k = np.argwhere(led_at)
        say(f"LEDGES (over 1 m, one ground mesh over another) at {_fmt_runs(res['ledges'], 10)}, up to {res['ledge_max']:.1f} m, "
            f"{np.abs(lats[k[:, 1]]).min():.0f}-{np.abs(lats[k[:, 1]]).max():.0f} m beside the road")
    else:
        say("ground: no ledges within 60 m")
    # ---- the coarser detail levels (drawn further away, and close up on lower settings)
    for lod in (1, 2):
        t1, i1, n1_ = ground_tris(W1, tree, 30.0, lod)
        c1 = as_collision(t1, i1, n1_)
        r1 = np.array([bool(ROAD_RE.search(m)) for m in n1_] or [False])
        b1, o1, h1_ = np.zeros(len(P), bool), np.zeros(len(P), bool), np.zeros(len(P), bool)
        for lat in (-1.5, 0.0, 1.5):
            q = P[:, :2] + n * lat
            z, ti = probe(c1, q, P[:, 2], above=12.0)
            b1 |= (ti >= 0) & ~r1[i1[np.maximum(ti, 0)]]
            o1 |= np.isfinite(z) & (z > P[:, 2] + 1.0)
            h1_ |= (ti < 0) | (z < P[:, 2] - 1.0)
        res[f"lod{lod}"] = {"ground over": _runs(s, b1, 3.0), "above": _runs(s, o1, 3.0), "low": _runs(s, h1_, 3.0)}
        say(f"detail level {lod}: " + (", ".join(f"{k.upper()} at {_fmt_runs(v, 6)}" for k, v in res[f"lod{lod}"].items() if v)
                                       or "the road on top all the way"))

    # ---- the original's ground under the originals of what stands near the new road
    things = []
    for p in new_paths:
        o = {x[0]: x for x in W0.comp.get(old_of[p], [])}
        for i, ow, L, M, S, m in W1.comp[p]:
            if not _is_thing(ow, m) or tree.query(L[:2])[0] > NEAR_M or L[2] < P[:, 2].min() - 300:
                continue
            if i in o:
                things.append((ow, m, L, M, S, o[i][2], o[i][3]))
    inst = []
    for p in new_paths:
        old = {}
        if old_of[p] in W0.pk:
            for i, _ow, _nm, X, _on in instances(W0, old_of[p], W0.comp[old_of[p]]):
                old[i] = X
        for i, ow, nm, X, on in instances(W1, p, W1.comp[p]):
            if i not in old or len(old[i]) != len(X):
                continue
            k = np.flatnonzero(on)
            if not len(k):
                continue
            k = k[tree.query(X[k, :2], workers=-1)[0] <= NEAR_M]
            if len(k):
                inst.append((ow, nm, X[k], old[i][k]))
    src = [x[5][:2] for x in things] + [x for q in inst for x in q[3][:, :2]]
    if not src:
        return res
    src = np.array(src)
    key = np.unique(np.round(src / 8).astype(int), axis=0) * 8.0
    t0, i0, n0 = ground_tris(W0, cKDTree(key), 20.0)
    col0 = as_collision(t0, i0, n0)

    def high(co, X, up=3.0):
        z, _ = probe(co, X[:, :2], X[:, 2], above=up)
        return X[:, 2] - z

    flo = []
    if things:
        F1, F0, at = [], [], []
        for k, (_ow, m, L, M, S, L0, M0) in enumerate(things):
            f1, f0 = _foot(W1, m, M, S), _foot(W1, m, M0, S)
            F1.append(f1 + L)
            F0.append(f0 + L0)
            at.append((len(f1), len(f0)))
        h1, h0 = high(col, np.vstack(F1)), high(col0, np.vstack(F0))
        a = b = 0
        for (n1, n0_), (ow, m, L, _M, _S, _L0, _M0) in zip(at, things):
            x1, x0 = h1[a:a + n1], h0[b:b + n0_]
            a, b = a + n1, b + n0_
            if not np.isfinite(x1).any():
                g1 = 99.0
            else:
                g1 = float(np.nanmin(x1))
            g0 = float(np.nanmin(x0)) if np.isfinite(x0).any() else np.nan
            # (the foot that comes nearest the ground: a thing all in the air; and its worst foot, a thing tipped out)
            w1 = float(np.nanmax(x1)) if np.isfinite(x1).any() else 99.0
            w0 = float(np.nanmax(x0)) if np.isfinite(x0).any() else np.nan
            if not np.isfinite(g0):
                continue
            d, j = tree.query(L[:2])
            up = g1 - max(g0, 0.0)
            tip = w1 - max(w0, 0.0)
            if up > FLOAT_M or tip > 2 * FLOAT_M:
                flo.append((max(up, 0.0), float(tip), float(s[j]), float(d), ow.split("_UAID")[0], m.rsplit("/", 1)[-1]))
    res["n_things"] = len(things)
    res["floating"] = sorted(flo, key=lambda x: -max(x[0], x[1] / 2))
    n_i = n_f = n_road = 0
    solid = collections.defaultdict(list)  # what isn't grass on the road
    for ow, m, L, _M, _S, _L0, _M0 in things:
        d, j = tree.query(L[:2])
        if d < 1.8 and abs(L[2] - P[j, 2]) < 2.5 and not re.search("Gantry|Race|Line|Arch|Firework|Start|Finish", ow + m):
            solid[m.rsplit("/", 1)[-1]].append(float(s[j]))
    fi = collections.defaultdict(list)
    hw = 2.6
    for ow, nm, X, X0 in inst:
        h1, h0 = high(col, X), high(col0, X0)
        up = h1 - np.maximum(h0, 0.0)
        ok = np.isfinite(h0)
        bad_ = ok & ((up > FLOAT_M) | ~np.isfinite(h1))
        n_i += int(ok.sum())
        n_f += int(bad_.sum())
        lab = re.sub(r"_\d+$", "", nm) if not ow.startswith("InstancedFoliage") else "foliage tool"
        d, j = tree.query(X[:, :2])
        on_r = d < hw
        n_road += int(on_r.sum())
        if on_r.any() and lab != "foliage tool" and not re.search("grass|^DA_", lab, re.I):
            solid[lab] += [float(x) for x in s[j[on_r]]]
        for k in np.flatnonzero(bad_):
            fi[(ow.split("_")[0], lab)].append((float(up[k]) if np.isfinite(h1[k]) else 99.0, float(s[j[k]]), float(d[k])))
    res["inst"] = (n_i, n_f, n_road)
    res["inst_float"] = dict(fi)
    res["solid"] = {k: sorted(v) for k, v in solid.items()}
    if solid:
        say("STANDING ON THE ROAD: " + "; ".join(f"{len(v)} {k} at {min(v):.0f}-{max(v):.0f} m" for k, v in solid.items()))
    say(f"objects: {len(things)} within {NEAR_M:.0f} m, {len(flo)} FLOATING" + (": " + "; ".join(
        f"{m or ow} +{u:.1f}/{tp:.1f} m at {a:.0f} m ({d:.0f} m off)" for u, tp, a, d, ow, m in res["floating"][:10]) if flo else ""))
    say(f"instances: {n_i} within {NEAR_M:.0f} m, {n_f} FLOATING; {n_road} ON THE ROAD (within {hw} m of its middle)")
    res["_col"], res["_P"], res["_s"], res["_n"], res["_names"], res["_idx"], res["_top"] = col, P, s, n, names, idx, top
    return res
