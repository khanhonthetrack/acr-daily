# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""More of an actor in a cooked zen package (UE 5.6): extra imports, cloned
static mesh actors (with another mesh and place) and the level's actor list.

Used for more ground under a stage than the level's backdrop actors give:
each extra filler tile is a clone of a backdrop actor showing its own
reshaped copy of a backdrop mesh.

Header layout (after the summary and the name batch): imported public export
hashes (u64 each), import map (u64 FPackageObjectIndex each: type 2 = package
import, (imported package index << 32) | hash index), export map, export
bundles, dependency headers and entries, imported package names (name batch
+ u32 number per name), cell maps. The container header's import list of a
package is rebuilt from its imported package names when the container is
written, so it follows automatically.
"""

from __future__ import annotations

import struct

import numpy as np

from ..extract.zen import Package, read_name_batch
from .rename import export_hash
from .zen_append import NewExport, append_exports
from .zen_write import SUMMARY, _name_batch, _name_batch_end, rewrite_package

PACKAGE_IMPORT = 2


def add_imports(d: bytes, new: list[tuple[str, str]]) -> tuple[bytes, list[int]]:
    """new: [(package name, object path in that package)] -> (package data,
    the import indices; a reference to import i is the FPackageIndex -(i + 1))."""
    pk = Package(d)
    summ = list(struct.unpack_from(SUMMARY, d, 0))
    header_size = summ[1]
    nb_end, hv = _name_batch_end(d, struct.calcsize(SUMMARY))

    ipn_off = pk.imported_pkg_names_off
    ipn_names, p = read_name_batch(d, ipn_off)
    ipn_end = p + 4 * len(ipn_names)
    nums = list(struct.unpack_from(f"<{len(ipn_names)}I", d, p))
    full = [n if k == 0 else f"{n}_{k - 1}" for n, k in zip(ipn_names, nums)]
    n_hash = (pk.import_map_off - pk.imported_hashes_off) // 8
    hashes, imports, out = [], [], []
    for pkg, obj in new:
        if pkg in full:
            pi = full.index(pkg)
        else:
            pi = len(full)
            full.append(pkg)
            ipn_names.append(pkg)  # package paths end in a letter or digit run without '_': number 0
            nums.append(0)
        hashes.append(export_hash(obj))
        imports.append((PACKAGE_IMPORT << 62) | (pi << 32) | (n_hash + len(hashes) - 1))
        out.append(len(pk.imports) + len(imports) - 1)

    _, ipn_hv = _name_batch_end(d, ipn_off)
    dh, di = 8 * len(hashes), 8 * len(imports)
    new_ipn = _name_batch(ipn_names, ipn_hv or hv or 0xC1640000, ipn_off + dh + di) + struct.pack(
        f"<{len(nums)}I", *nums
    )
    dn = len(new_ipn) - (ipn_end - ipn_off)
    for k in range(6, 15):  # offset fields of the summary
        if summ[k] <= 0 and k >= 13:
            continue  # absent cell maps
        o = summ[k]
        o += dh if o > pk.imported_hashes_off else 0  # everything after the hashes
        o += di if summ[k] > pk.import_map_off else 0  # after the import map
        o += dn if summ[k] > ipn_off else 0
        summ[k] = o
    summ[1] = header_size + dh + di + dn
    head = (
        struct.pack(SUMMARY, *summ)
        + d[struct.calcsize(SUMMARY) : pk.import_map_off]  # name batch + old hashes
        + struct.pack(f"<{len(hashes)}Q", *hashes)
        + d[pk.import_map_off : pk.export_map_off]
        + struct.pack(f"<{len(imports)}Q", *imports)
        + d[pk.export_map_off : ipn_off]
        + new_ipn
        + d[ipn_end:header_size]
    )
    assert nb_end <= pk.imported_hashes_off
    return head + d[header_size:], out


def _actor_list(b: bytes, n_exports: int, known: int, actors: set | None = None) -> tuple[int, int]:
    """(byte offset of the count, count) of the level's actor list: an int32
    count followed by that many export references (index + 1, 0 = none), one
    of them the actor `known` (an export index). ULevel::Serialize writes it
    right after the level's properties (TArray<AActor*> Actors).
    actors: the export indices that are actors of this level (outer = the
    level); when given, every entry must be one of them or empty, which
    pins the list down also in small World Partition cells (a few actors;
    without it at least 8 entries are required)."""
    best = None
    lo = 1 if actors is not None else 8
    ok_refs = None if actors is None else np.array(sorted({a + 1 for a in actors} | {0}))
    for k in range(0, len(b) - 8):
        n = struct.unpack_from("<i", b, k)[0]
        if not (lo <= n <= (len(b) - k - 4) // 4):
            continue
        A = np.frombuffer(b, "<i4", n, k + 4)
        if not ((A >= 0).all() and (A <= n_exports).all() and (A == known + 1).any()):
            continue
        if ok_refs is not None and not np.isin(A, ok_refs).all():
            continue
        if best is None or n > best[1]:
            best = (k, n)
    if best is None:
        raise ValueError("actor list of the level not found")
    return best


def clone_static_mesh_actors(
    d: bytes,
    level: int,
    actor: int,
    comp: int,
    clones: list[tuple[int, np.ndarray]],
    old_loc_cm: np.ndarray,
    a_pl: bytes | None = None,
    c_pl: bytes | None = None,
) -> bytes:
    """Clones of a static mesh actor (export `actor` with its root component
    `comp`, which shows mesh import M at old_loc_cm) in the persistent level
    (export `level`): clones = [(mesh import index, location cm)]. Each clone
    is the actor and its component, renamed <name>_<k> with its own actor
    GUID, added to the level's actor list. a_pl/c_pl: the payloads to clone
    (default: as in d; e.g. the unmoved ones when d already moved the actor)."""
    import hashlib

    pk = Package(d)
    n0 = len(pk.exports)
    a_pl = a_pl if a_pl is not None else pk.export_bytes(pk.exports[actor])
    c_pl = c_pl if c_pl is not None else pk.export_bytes(pk.exports[comp])
    name = pk.exports[actor].name
    q_guid = a_pl.find(name.encode() + b"\0")  # the actor's label, then its GUID (16 bytes)
    q_guid = q_guid + len(name) + 1 if q_guid >= 0 and q_guid + len(name) + 17 <= len(a_pl) else -1
    comp_ref = struct.pack("<i", comp + 1)
    if a_pl.count(comp_ref) < 1:
        raise ValueError("the actor does not reference its component")
    loc_b = struct.pack("<3d", *np.asarray(old_loc_cm, np.float64))
    if c_pl.count(loc_b) != 1:
        raise ValueError("the component's location not found once")
    mesh_refs = [
        q for q in range(0, len(c_pl) - 3) if struct.unpack_from("<i", c_pl, q)[0] < 0 and q + 4 <= c_pl.find(loc_b)
    ]
    imp_refs = [q for q in mesh_refs if -struct.unpack_from("<i", c_pl, q)[0] - 1 < len(pk.imports)]
    # StaticMesh is the component's first property (index 4): right after the
    # unversioned header. Components with override materials hold more import
    # references before the location (Monte Carlo rockfaces)
    from ..extract.unversioned import Reader

    q_first = None
    try:
        r = Reader(c_pl, 0)
        pres, _ = r.header_full()
        if pres and pres[0] == 4 and r.p in imp_refs:
            q_first = r.p
    except Exception:
        pass
    if q_first is None and len(imp_refs) != 1:
        raise ValueError(f"the component's mesh reference is ambiguous ({len(imp_refs)} candidates)")
    q_mesh = q_first if q_first is not None else imp_refs[0]
    adds = []
    for k, (imp, loc) in enumerate(clones):
        na, nc = n0 + 2 * k, n0 + 2 * k + 1
        remap = {actor: na, comp: nc}
        ap = bytearray(a_pl.replace(comp_ref, struct.pack("<i", nc + 1)))
        if q_guid >= 0:  # actors are known by their GUID: each clone its own
            ap[q_guid : q_guid + 16] = hashlib.md5(f"{name}_{k + 1}#{len(clones)}".encode()).digest()
        cp = bytearray(c_pl.replace(loc_b, struct.pack("<3d", *np.asarray(loc, np.float64))))
        struct.pack_into("<i", cp, q_mesh, -(imp + 1))
        adds.append(NewExport(actor, f"{name}_{k + 1}", bytes(ap), None, remap))
        adds.append(NewExport(comp, pk.exports[comp].name, bytes(cp), na, remap))
    new_actors = [n0 + 2 * k for k in range(len(clones))]
    d = append_exports(d, adds, [], {level: new_actors})
    # the level's actor list
    pk = Package(d)
    lb = pk.export_bytes(pk.exports[level])
    lvl_actors = {i for i, e in enumerate(pk.exports[:n0]) if e.outer == level}
    k, n = _actor_list(lb, n0, actor, lvl_actors)
    end = k + 4 + 4 * n
    nb = (
        lb[:k]
        + struct.pack("<i", n + len(new_actors))
        + lb[k + 4 : end]
        + struct.pack(f"<{len(new_actors)}i", *[a + 1 for a in new_actors])
        + lb[end:]
    )
    return rewrite_package(pk, {level: nb})
