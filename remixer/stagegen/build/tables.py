# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Add entries to the game's track tables (cooked DataTables, unversioned):
a generated stage gets its own rows, made from the source stage's rows.

A DataTable export: properties, i32 row count, then per row an FName row name
and the row struct. Rows reference other tables through row handles, stored
as `00 05 <FName table> <FName row>` (18 bytes; arrays of them are an i32
count followed by the elements). Display names are FTexts referencing a string
table (`u32 flags, i8 history 11, FName table, FString key`); copies get a
plain text instead (`u32 flags, i8 history 0, FString namespace, FString key,
FString source`).
"""

from __future__ import annotations

import struct

from ..extract.unversioned import Reader
from ..extract.zen import Package
from .zen_write import rewrite_package


def _fstring(s: str) -> bytes:
    if s.isascii():
        b = s.encode("ascii") + b"\0"
        return struct.pack("<i", len(b)) + b
    b = s.encode("utf-16-le") + b"\0\0"  # negative length = UTF-16 characters
    return struct.pack("<i", -(len(b) // 2)) + b


class Table:
    def __init__(self, pk: Package):
        self.pk = pk
        self.names = list(pk.names)
        e = pk.exports[0]
        b = pk.export_bytes(e)
        r = Reader(pk.d, e.data_offset)
        r.header_full()
        for k in range(r.p - e.data_offset, min(len(b) - 12, 64)):
            n, ni, nn = struct.unpack_from("<iii", b, k)
            if 0 < n < 100000 and 0 <= ni < len(self.names) and nn == 0:
                self.count_off, count = k, n
                break
        else:
            raise ValueError("row count not found")
        self.head = b[: self.count_off]
        self.rows: list[list] = []  # [name, bytes]
        offs = self._row_offsets(b, self.count_off + 4, count)
        for a, z in zip(offs, offs[1:] + [len(b)]):
            self.rows.append([self.names[struct.unpack_from("<i", b, a)[0]], bytearray(b[a:z])])

    @staticmethod
    def _covered(b, k):
        """Number of properties an unversioned header at k covers (fragments of
        u16: skip 7 bits, has-zeroes 1, is-last 1, values 7), or None."""
        total = 0
        for _ in range(8):
            if k + 2 > len(b):
                return None
            f = struct.unpack_from("<H", b, k)[0]
            total += (f & 0x7F) + (f >> 9)
            k += 2
            if (f >> 8) & 1:
                return total
        return None

    def _row_offsets(self, b, start, count):
        """Rows of one table share the struct, so their headers cover the same
        number of properties (the bytes differ when a zero mask is present).

        A soft object path inside a row is two names, the package's path and the asset's own
        name: the asset name can pass for the start of the next row (ACR DAILY, 12 Dec 2026: in
        the game's 0.7 DT_TracksTextures, HafrenNorthCut1Reverse_Elevation's
        T_HafrenNorthCut1ReverseAltimetry, followed by bytes that look like a row header). Taken
        as one, it split that row in two, the table's last row swallowed a real one, and the
        rewritten table carried bytes past its row count: the game's loader stops on that
        ("Serial size mismatch") and crashes as it starts. A name right after the path it ends
        is never a row's."""
        offs = [start]
        sig = self._covered(b, start + 8)
        while len(offs) < count:
            k = offs[-1] + 10
            while k < len(b) - 10:
                ni, nn = struct.unpack_from("<ii", b, k)
                in_handle = b[k - 2 : k] == b"\x00\x05" or (k >= 10 and b[k - 10 : k - 8] == b"\x00\x05")
                if (
                    0 <= ni < len(self.names)
                    and nn == 0
                    and not in_handle
                    and not self.names[ni].startswith("/")
                    and self.names[ni] != "None"
                    and not self._asset_of_path(b, k, ni)
                    and self._covered(b, k + 8) == sig
                ):
                    offs.append(k)
                    break
                k += 1
            else:
                raise ValueError(f"only {len(offs)} of {count} rows found")
        return offs

    def _asset_of_path(self, b, k, ni):
        """Whether the name at k (index ni) is the asset name of a soft object path whose package
        name is the 8 bytes before it ('/Game/.../T_X' then 'T_X')."""
        if k < 8:
            return False
        pi, pn = struct.unpack_from("<ii", b, k - 8)
        if not (0 <= pi < len(self.names)) or pn != 0:
            return False
        path = self.names[pi]
        return path.startswith("/") and path.rsplit("/", 1)[-1].split(".")[0] == self.names[ni]

    # -- names
    def idx(self, name: str) -> int:
        if name not in self.names:
            self.names.append(name)
        return self.names.index(name)

    def fname(self, name: str) -> bytes:
        return struct.pack("<ii", self.idx(name), 0)

    # -- rows
    def row(self, name: str) -> bytearray:
        for n, r in self.rows:
            if n == name:
                return r
        raise KeyError(name)

    def copy_row(self, template: str, new_name: str, rename: dict[str, str]) -> bytearray:
        """Copy a row; FName references (8-byte index+number at any offset that
        decodes to a name in `rename`) are redirected; the row name is set."""
        src = bytes(self.row(template))
        out = bytearray(src)
        struct.pack_into("<ii", out, 0, self.idx(new_name), 0)
        k = 8
        while k <= len(out) - 8:
            ni, nn = struct.unpack_from("<ii", out, k)
            if 0 <= ni < len(self.names) and nn == 0 and self.names[ni] in rename:
                struct.pack_into("<ii", out, k, self.idx(rename[self.names[ni]]), 0)
                k += 8
                continue
            k += 1
        self.rows.append([new_name, out])
        return out

    def replace_texts(self, row: bytearray, texts: list[tuple[str, str]]) -> bytearray:
        """Replace the row's string-table FTexts, in order, by plain texts
        [(key, text)]. Returns the new row bytes (stored in place)."""
        st = {i for i, n in enumerate(self.names) if "/Localization/" in n}
        out = bytearray()
        k = 0
        t = 0
        while k < len(row):
            if t < len(texts) and k + 17 <= len(row) and row[k + 4] == 11:
                ni, nn = struct.unpack_from("<ii", row, k + 5)
                if ni in st:
                    n_key = struct.unpack_from("<i", row, k + 13)[0]
                    if 0 < n_key < 256:
                        key, text = texts[t]
                        out += row[k : k + 4] + bytes([0]) + _fstring("Stagegen") + _fstring(key) + _fstring(text)
                        k += 13 + 4 + n_key
                        t += 1
                        continue
            out.append(row[k])
            k += 1
        row[:] = out
        return row

    def append_handle(self, row: bytearray, table: str, new_row: str, after_row: str):
        """Append a row handle (table, new_row) to the array that contains the
        handle (table, after_row): count +1, element after its last element."""
        el = bytes([0, 5]) + self.fname(table)
        anchor = el + self.fname(after_row)
        a = bytes(row).find(anchor)
        if a < 0:
            raise ValueError(f"handle {table}/{after_row} not found")
        # walk back over earlier elements of the same table to the array start
        start = a
        while (
            start >= 18
            and bytes(row[start - 18 : start - 16]) == bytes([0, 5])
            and struct.unpack_from("<i", row, start - 16)[0] == self.idx(table)
        ):
            start -= 18
        n = struct.unpack_from("<i", row, start - 4)[0]
        if not (0 < n < 1000) or bytes(row[start + 18 * (n - 1) : start + 18 * (n - 1) + 2]) != bytes([0, 5]):
            raise ValueError("array layout not understood")
        struct.pack_into("<i", row, start - 4, n + 1)
        end = start + 18 * n
        row[end:end] = el + self.fname(new_row)

    def handles(self, row: bytes, table: str) -> list[str]:
        """Row names of all handles into `table` in this row, in order."""
        ti = self.names.index(table) if table in self.names else -1
        out = []
        k = 0
        while k <= len(row) - 18:
            if row[k] == 0 and row[k + 1] == 5 and struct.unpack_from("<ii", row, k + 2) == (ti, 0):
                ri = struct.unpack_from("<i", row, k + 10)[0]
                out.append(self.names[ri])
                k += 18
                continue
            k += 1
        return out

    def keep_handles(self, row: bytearray, table: str, keep: set[str]):
        """Drop handles into `table` whose row is not in `keep` (array counts
        adjusted)."""
        ti = self.idx(table)
        k = 0
        while k <= len(row) - 18:
            if row[k] == 0 and row[k + 1] == 5 and struct.unpack_from("<ii", row, k + 2) == (ti, 0):
                ri = struct.unpack_from("<i", row, k + 10)[0]
                if self.names[ri] in keep:
                    k += 18
                    continue
                # array start: walk back over elements of the same table
                s = k
                while (
                    s >= 18
                    and bytes(row[s - 18 : s - 16]) == b"\x00\x05"
                    and struct.unpack_from("<i", row, s - 16)[0] == ti
                ):
                    s -= 18
                n = struct.unpack_from("<i", row, s - 4)[0]
                if not 0 < n < 1000:
                    raise ValueError("handle is not in an array")
                struct.pack_into("<i", row, s - 4, n - 1)
                del row[k : k + 18]
                continue
            k += 1

    # -- rows from another version of the same table (another mod's)
    def shares_names(self, other: Table, n: int) -> bool:
        """Whether both name maps start with the same n names (mods that add rows keep the base
        game's names where they were and append theirs)."""
        return len(self.names) >= n and len(other.names) >= n and self.names[:n] == other.names[:n]

    def import_row(self, src: Table, name: str, common: int) -> bytearray:
        """Copy row `name` of `src` (another version of this table whose first `common` names are
        ours too). FName references to names past `common` are translated to our name map; those
        before it mean the same in both and stay as they are."""
        out = bytearray(src.row(name))
        k = 0
        while k <= len(out) - 8:
            ni, nn = struct.unpack_from("<ii", out, k)
            if common <= ni < len(src.names) and nn == 0:
                struct.pack_into("<ii", out, k, self.idx(src.names[ni]), 0)
                k += 8
                continue
            k += 1
        if self.names[struct.unpack_from("<i", out, 0)[0]] != name:
            raise ValueError(f"row {name}: its name did not survive the copy")
        self.rows.append([name, out])
        return out

    def handle_arrays(self, row: bytes) -> list[tuple[str, list[str]]]:
        """The arrays of row handles in a row: [(table, [row names])]. A run of handles into one
        table counts only when the i32 before it is its length (a single handle is not an
        array)."""
        out = []
        k = 0
        while k <= len(row) - 18:
            if row[k] == 0 and row[k + 1] == 5:
                ti = struct.unpack_from("<i", row, k + 2)[0]
                if 0 <= ti < len(self.names) and k >= 4:
                    n = 0
                    while (
                        k + 18 * (n + 1) <= len(row)
                        and row[k + 18 * n : k + 18 * n + 2] == b"\x00\x05"
                        and struct.unpack_from("<i", row, k + 18 * n + 2)[0] == ti
                    ):
                        n += 1
                    if struct.unpack_from("<i", row, k - 4)[0] == n:
                        rows = [self.names[struct.unpack_from("<i", row, k + 18 * j + 10)[0]] for j in range(n)]
                        out.append((self.names[ti], rows))
                        k += 18 * n
                        continue
            k += 1
        return out

    def set_float(self, row: bytearray, old: float, new: float, nth: int = 0):
        pat = struct.pack("<f", old)
        k = -1
        for _ in range(nth + 1):
            k = bytes(row).find(pat, k + 1)
            if k < 0:
                raise ValueError(f"float {old} not found")
        struct.pack_into("<f", row, k, new)

    # -- write
    def build(self) -> bytes:
        body = bytearray(self.head) + struct.pack("<i", len(self.rows))
        for _, r in self.rows:
            body += r
        return rewrite_package(self.pk, {0: bytes(body)}, self.names)


DB = "acr/Content/Data/Database/Main/"
T_LEVELS = DB + "Common/DT_Levels.uasset"
T_TRACKS = DB + "TrackSelection/DT_Tracks.uasset"
T_VARIANTS = DB + "TrackSelection/DT_TracksVariants.uasset"
T_LOCATIONS = DB + "TrackSelection/DT_TracksLocations.uasset"
T_TEXTURES = DB + "TrackSelection/DT_TracksTextures.uasset"  # row name -> menu picture


# "_Stagegen_": never read back as source data. The number before _P sets the load order among
# mods (iostore.pak_order): this container holds every other mod's menu rows plus ours, so it
# must win over theirs: a mod that adds a stage the same way (e.g. a "..._registry_99_P") would
# otherwise hide our stages from the menu.
TABLES_PAK = "pakchunk99-Tables_Stagegen_9999_P"
OLD_TABLES_PAKS = ("pakchunk99-Tables_Stagegen_9_P",)  # earlier names: removed on rewrite
# next to TABLES_PAK: the other mods' table containers it was built from (see tables_stale)
TABLE_SOURCES = ".sources.json"
STAGE_META = ".stagegen.json"  # next to an own-level container: {level, name, display, ...}


def build_tables(fs, stages: list[dict]) -> tuple[dict, list[str]]:
    """Menu rows for several generated stages ({level, name, display}) on
    top of the tables in `fs` (which should include other mods, e.g. WRCG,
    but not stagegen containers). Returns ({table path: package bytes}, notes)."""
    tabs, used, notes = {}, {}, []
    for p in (T_LEVELS, T_TRACKS, T_VARIANTS, T_LOCATIONS, T_TEXTURES):
        used[p], data, n_ = top_readable(fs, p)
        tabs[p] = Table(Package(data))
        notes += n_
    for p, t in tabs.items():
        notes += _merge_mods(fs, p, t, used[p])
    for s in stages:
        notes += _add_stage(
            tabs[T_LEVELS],
            tabs[T_TRACKS],
            tabs[T_VARIANTS],
            tabs[T_LOCATIONS],
            s["level"],
            s["name"],
            s["display"],
            tx=tabs[T_TEXTURES],
            textures=s.get("menu_textures") or {},
            stats={"length_km": s.get("length_km"), "elevation": s.get("elevation")},
        )
    return {p: t.build() for p, t in tabs.items()}, notes


def top_readable(fs, path: str):
    """The copy of a table the game would use (the last loaded) if it can be read, else the last one that can: a mod's
    versioned copy (JAnVi Sim Tech's stages, zen.VersionedPackage) is left out, its rows with it (ACR DAILY 13 Dec
    2026: with JAnVi in the game every REMIX and licence stage failed). So is a mod's copy whose rows can't be told
    apart ("only 60 of 70 rows found", 31 Dec 2026: every stage of a licence failed the same way), as _merge_mods does
    with the copies under it. -> (container, package bytes, notes)."""
    import os

    from ..extract.zen import is_versioned

    versions = [c for c in fs.containers if path in c.files]
    notes = []
    for c in reversed(versions):
        data = c.read(path)
        why = "a versioned package" if is_versioned(data) else ""
        if not why:
            try:
                Table(Package(data))
                return c, data, notes
            except ValueError as e:
                why = str(e)
        table = path.rsplit("/", 1)[-1].removesuffix(".uasset")
        notes.append(f"{table} of {os.path.basename(c.utoc)} not read ({why}): its rows left out")
    raise ValueError(f"{path}: no copy that can be read" + (f" ({notes[-1]})" if notes else ""))


def _merge_mods(fs, path: str, t: Table, winner=None) -> list[str]:
    """Bring into `t` (the version of a table the game would use: the last loaded) what every
    other mod's version adds: rows it has and `t` lacks, and row handles it appends to an array
    of a row both have (e.g. a stage added to a location's Tracks). Without this, of several mods
    that each add stages by replacing the table, only the last one's stages show in the menu.
    A mod whose name map doesn't start with the base game's names is left out (noted)."""
    import os

    versions = [c for c in fs.containers if path in c.files]
    base = [c for c in versions if os.path.basename(os.path.dirname(c.utoc)) != "~mods"]
    mods = [c for c in versions if c not in base]
    if len(mods) < 2 or not base:
        return []  # one mod or none: `t` is all there is
    common = len(Table(Package(base[-1].read(path))).names)
    notes = []
    table = path.rsplit("/", 1)[-1].removesuffix(".uasset")
    winner = winner or fs.index[path][0]
    for c in reversed(mods):  # the most important first
        if c is winner:
            continue
        mod = os.path.basename(c.utoc)
        try:
            src = Table(Package(c.read(path)))
        except ValueError as e:
            notes.append(f"{table} of {mod} not read ({e}): its rows left out")
            continue
        if not (t.shares_names(src, common)):
            notes.append(f"{table} of {mod}: names in another order, its rows left out")
            continue
        have = {n for n, _ in t.rows}
        added = [n for n, _ in src.rows if n not in have]
        for n in added:
            t.import_row(src, n, common)
        grown = 0
        for n, r in src.rows:
            if n in added:
                continue
            mine = t.row(n)
            arrays = dict(t.handle_arrays(mine))
            for tab, rows in src.handle_arrays(r):
                if tab not in arrays or not arrays[tab]:
                    continue
                for new in rows:
                    if new not in arrays[tab]:
                        t.append_handle(mine, tab, new, arrays[tab][-1])
                        arrays[tab].append(new)
                        grown += 1
        if added or grown:
            notes.append(f"{table}: {len(added)} rows and {grown} list entries from {mod}")
    return notes


def stage_entries(
    fs,
    level: str,
    new: str,
    display: str,
    length_km: float = 0,
    textures: dict | None = None,
    elevation: list | None = None,
) -> tuple[dict, list[str]]:
    """Rows for one generated stage (see build_tables)."""
    return build_tables(
        fs,
        [
            {
                "level": level,
                "name": new,
                "display": display,
                "menu_textures": textures or {},
                "length_km": length_km,
                "elevation": elevation,
            }
        ],
    )


def set_variant_stats(row: bytearray, length_km: float, z_min: float, z_max: float) -> bool:
    """The numbers the stage menu shows: length (float, km) followed by the
    elevation range (two doubles, m). Found by that shape (a length of 0.5-60
    km, then min < max within -500..5000 m), as the offset depends on the
    row's struct header. Returns whether it was found."""
    for k in range(8, len(row) - 20):
        L = struct.unpack_from("<f", row, k)[0]
        a, b = struct.unpack_from("<2d", row, k + 4)
        if 0.5 <= L <= 60 and -500 <= a < b <= 5000 and b - a < 3000 and a == round(a) and b == round(b):
            struct.pack_into("<f", row, k, float(length_km))
            struct.pack_into("<2d", row, k + 4, float(round(z_min)), float(round(z_max)))
            return True
    return False


def _texture_handles(tab: Table, tx: Table, row) -> list[str]:
    """The DT_TracksTextures rows a row of another table names through its row handles
    (`00 05 <FName TracksTextures> <FName row>`), in order, each once.

    Never by any 8 bytes that read as a name of one (ACR DAILY, 14 Dec 2026, issue #140): a stage put in
    before adds names to the table (SGN10BAC40CSaverneTrack, index 267); the next stage's template row,
    the game's Bollene, holds the bytes 0b 01 00 00 00 00 00 00 in its data, read as that name; its copy
    was "renamed" there, the row broken, and the game crashed as it started. Every licence stage after
    the first in ~mods' order was, once the names fell that way."""
    if "TracksTextures" not in tab.names:
        return []
    ti = tab.names.index("TracksTextures")
    rows = {n for n, _ in tx.rows}
    out = []
    k = 0
    while k <= len(row) - 18:
        if row[k] == 0 and row[k + 1] == 5 and struct.unpack_from("<ii", row, k + 2) == (ti, 0):
            ri, rn = struct.unpack_from("<ii", row, k + 10)
            if 0 <= ri < len(tab.names) and rn == 0:
                n = tab.names[ri]
                if n in rows and n not in out:
                    out.append(n)
                k += 18
                continue
        k += 1
    return out


def _texture_rows(va: Table, tx: Table, variant_row) -> tuple[str, str] | None:
    """The route map and elevation rows of DT_TracksTextures a variant row
    shows (<prefix>_VariantMap, <prefix>_Elevation: row handles), or None."""
    rows = {n for n, _ in tx.rows}
    for n in _texture_handles(va, tx, variant_row):
        if n.endswith("_VariantMap"):
            prefix = n[: -len("_VariantMap")]
            if prefix + "_Elevation" in rows:
                return n, prefix + "_Elevation"
    return None


def _texture_refs(tab: Table, tx: Table, row) -> list[str]:
    """The DT_TracksTextures rows a row of another table names (row handles), in order."""
    return _texture_handles(tab, tx, row)


def _texture_path(tx: Table, row_name: str) -> tuple[str, str] | None:
    """(package, asset) a DT_TracksTextures row points at: a /Game/ package
    name followed by its asset name in the row."""
    r = tx.row(row_name)
    found = []
    for k in range(0, len(r) - 7):
        ni, nn = struct.unpack_from("<ii", r, k)
        if 0 <= ni < len(tx.names) and nn == 0:
            found.append(tx.names[ni])
    for a, b in zip(found, found[1:]):
        if a.startswith("/Game/") and a.rsplit("/", 1)[1] == b:
            return a, b
    return None


def _add_stage(
    lv: Table,
    tr: Table,
    va: Table,
    lo: Table,
    level: str,
    new: str,
    display: str,
    tx: Table | None = None,
    textures: dict | None = None,
    stats: dict | None = None,
) -> list[str]:
    """Rows for a generated stage /Game/Levels/<new> made from <level>:
    DT_Levels, DT_Tracks, DT_TracksVariants (full forward + reverse) and the
    location's track list. textures {"FullForward": {"map": [package, asset],
    "elevation": [...]}, "FullReverse": ...}: the stage's own route map and
    elevation pictures (new DT_TracksTextures rows), else the original's."""
    notes = []
    lvl_path = f"/Game/Levels/{level}"
    lv_key = (
        next((n for n, r in lv.rows if struct.unpack_from("<i", r, 10)[0] == lv.names.index(lvl_path)), None)
        if lvl_path in lv.names
        else None
    )
    if lv_key is None:
        raise ValueError(f"no DT_Levels row for {lvl_path}")
    lv.copy_row(lv_key, new, {lvl_path: f"/Game/Levels/{new}", level: new})

    tr_key = next(n for n, r in tr.rows if lv_key in tr.handles(r, "Levels"))
    src_row = tr.row(tr_key)
    variants = tr.handles(src_row, "TracksVariants")
    fwd = next(v for v in variants if v.endswith("FullForward"))
    rev = next(v for v in variants if v.endswith("FullReverse"))
    loc_key = tr.handles(src_row, "TracksLocations")[0]

    for src_v, suffix, label in ((fwd, "FullForward", "Forward"), (rev, "FullReverse", "Reverse")):
        ren = {tr_key: new}
        own = (textures or {}).get(suffix)
        if tx is not None and own:
            pair = _texture_rows(va, tx, va.row(src_v))
            if pair:
                for src_row, kind in zip(pair, ("map", "elevation")):
                    old = _texture_path(tx, src_row)
                    if not old:
                        continue
                    new_row = f"{new}{suffix}_{'VariantMap' if kind == 'map' else 'Elevation'}"
                    tx.copy_row(src_row, new_row, {old[0]: own[kind][0], old[1]: own[kind][1]})
                    ren[src_row] = new_row
                notes.append(f"variant {new + suffix}: own route map and elevation ({', '.join(pair)} replaced)")
        row = va.copy_row(src_v, new + suffix, ren)
        if stats and stats.get("length_km") and stats.get("elevation"):
            z0, z1 = stats["elevation"]
            if set_variant_stats(row, stats["length_km"], z0, z1):
                notes.append(f"variant {new + suffix}: {stats['length_km']:.2f} km, {z0:.0f}-{z1:.0f} m")
        va.replace_texts(
            row,
            [
                (f"STAGEGEN_{new}_{suffix}_SHORT", f"{display} ({label})"),
                (f"STAGEGEN_{new}_{suffix}", f"{display} ({label})"),
            ],
        )
        notes.append(f"variant {new + suffix} from {src_v}")

    # the track selection's small preview: the track row's own picture row
    # (<stage>Track, e.g. HafrenSouthTrack -> T_HafrenSouthS4Base) showed the
    # original route; it shows the new forward route map instead
    ren_tr = {lv_key: new, fwd: new + "FullForward", rev: new + "FullReverse"}
    own_fwd = (textures or {}).get("FullForward")
    if tx is not None and own_fwd:
        for pic in _texture_refs(tr, tx, tr.row(tr_key)):
            old = _texture_path(tx, pic) if pic.endswith("Track") else None
            if old:
                tx.copy_row(pic, new + "Track", {old[0]: own_fwd["map"][0], old[1]: own_fwd["map"][1]})
                ren_tr[pic] = new + "Track"
                notes.append(f"track {new}: own preview picture ({pic} replaced)")
    row = tr.copy_row(tr_key, new, ren_tr)
    tr.keep_handles(row, "TracksVariants", {new + "FullForward", new + "FullReverse"})
    tr.replace_texts(row, [(f"STAGEGEN_{new}", display)])

    lo.append_handle(lo.row(loc_key), "Tracks", new, tr_key)
    notes.append(f"track {new} ({display}) under location {loc_key}, level key {new}, from {tr_key}")
    return notes


def table_sources(paks_dir: str) -> list[list]:
    """The other mods in ~mods that replace menu tables, as [container, bytes, mtime]: what our
    tables container merges (in load order). It holds a copy of their rows, so it must be
    rewritten when one of them is added, updated or removed."""
    import os
    from ..extract.iostore import Container, mod_containers

    want = (T_LEVELS, T_TRACKS, T_VARIANTS, T_LOCATIONS, T_TEXTURES)
    out = []
    for p in mod_containers(paks_dir):
        try:
            if not any(t in Container(p).files for t in want):
                continue
        except (OSError, ValueError):
            continue
        files = [f for f in (p, p[:-5] + ".ucas") if os.path.exists(f)]
        out.append(
            [
                os.path.basename(p),
                sum(os.path.getsize(f) for f in files),
                max(int(os.path.getmtime(f)) for f in files),
            ]
        )
    return out


def tables_stale(paks_dir: str) -> bool:
    """Whether our menu tables (if installed) were built from other mods' tables that have
    changed since (or by an earlier version that didn't record them)."""
    import json
    import os

    base = os.path.join(paks_dir, "~mods", TABLES_PAK)
    if not os.path.exists(base + ".utoc"):
        return False
    try:
        with open(base + TABLE_SOURCES, encoding="utf-8") as f:
            return json.load(f) != table_sources(paks_dir)
    except (OSError, ValueError):
        return True


def write_tables_container(paks_dir: str) -> list[str]:
    """(Re)write the shared menu-table container in ~mods from every
    installed own-level stage (its STAGE_META file); removed if none.
    Records the other mods' tables it merged (TABLE_SOURCES)."""
    import glob
    import json
    import os
    from ..extract.iostore import GameFS
    from . import container_header as CH
    from .cityhash import name_hash
    from .iostore_write import ChunkIn, container_header_chunk_id, write_container

    mods = os.path.join(paks_dir, "~mods")
    base = os.path.join(mods, TABLES_PAK)
    for name in (TABLES_PAK, *OLD_TABLES_PAKS):
        for ext in (".utoc", ".ucas", ".pak", TABLE_SOURCES):
            if os.path.exists(os.path.join(mods, name + ext)):
                os.remove(os.path.join(mods, name + ext))
    stages = []
    for p in sorted(glob.glob(os.path.join(mods, "*" + STAGE_META))):
        if os.path.exists(p[: -len(STAGE_META)] + ".utoc"):
            with open(p, encoding="utf-8") as f:
                stages.append(json.load(f))
    if not stages:
        return ["no generated stages installed: menu tables removed"]
    fs = GameFS(paks_dir, include_mods=True)
    tbl, notes = build_tables(fs, stages)
    cid = name_hash(TABLES_PAK)
    chunks, entries, headers = [], {}, {}
    for path, data in tbl.items():
        c = top_readable(fs, path)[0]  # (the copy the rows were read from, not a versioned one: its header too)
        i = c.files[path]
        if id(c) not in headers:
            h_i = next(k for k, x in enumerate(c.chunk_ids) if x[11] == 6)
            headers[id(c)] = CH.parse(c.read_entry(h_i))
        pid = struct.unpack_from("<Q", c.chunk_ids[i], 0)[0]
        orig = headers[id(c)].entries.get(pid, CH.StoreEntry())
        entries[pid] = CH.StoreEntry(
            [CH.package_id(n) for n in Package(data).imported_package_names()], orig.shader_maps
        )
        chunks.append(ChunkIn(c.chunk_ids[i], data, path))
    chunks.append(ChunkIn(container_header_chunk_id(cid), CH.build(CH.ContainerHeader(cid, entries))))
    with open(os.path.join(os.path.dirname(__file__), "empty_mod.pak"), "rb") as f:
        write_container(base, cid, chunks, f.read())
    with open(base + TABLE_SOURCES, "w", encoding="utf-8") as f:
        json.dump(table_sources(paks_dir), f)
    return notes
