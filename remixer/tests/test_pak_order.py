# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Load order of mod containers, and that our menu tables win over other mods' tables."""

import os

import pytest

from stagegen.build.tables import OLD_TABLES_PAKS, TABLES_PAK
from stagegen.extract.iostore import mod_containers, pak_order


def test_pak_order_from_name():
    assert pak_order("pakchunk0-Windows.utoc") == 0
    assert pak_order("zz_acrxs_s_acrxsptlousa_P.utoc") == 100
    assert pak_order("pakchunk99-WrcgTables_P.utoc") == 100
    assert pak_order("pakchunk99-Foo_Stagegen_9_P.utoc") == 1000
    assert pak_order("zz_acrxs_lousa_registry_99_P.utoc") == 10000
    assert pak_order("x_0_P.utoc") == 100


def test_our_tables_win_over_other_mods_tables():
    # a mod that registers its stage by replacing the menu tables with a high number (seen: _99_P)
    assert pak_order(TABLES_PAK + ".utoc") > pak_order("zz_acrxs_lousa_registry_99_P.utoc")
    assert "_Stagegen_" in TABLES_PAK  # never read back as source data
    assert TABLES_PAK not in OLD_TABLES_PAKS


def test_mods_read_in_load_order(tmp_path):
    # the menu tables are built on top of the mod the game would use: the highest pak_order
    mods = tmp_path / "~mods"
    mods.mkdir()
    for n in ["zz_b_99_P", "aa_a_P", "pakchunk99-Foo_Stagegen_9_P", TABLES_PAK, "pakchunk99-c_9_P"]:
        (mods / (n + ".utoc")).write_bytes(b"")
    order = [os.path.basename(p) for p in mod_containers(str(tmp_path))]
    assert order == ["aa_a_P.utoc", "pakchunk99-c_9_P.utoc", "zz_b_99_P.utoc"]


class _Mod:
    """A stand-in for a mod's container in ~mods holding replaced tables."""

    def __init__(self, name: str, tables: dict):
        self.utoc = os.path.join("x", "~mods", name + ".utoc")
        self.tabs = tables
        self.files = {p: i for i, p in enumerate(tables)}

    def read(self, path: str) -> bytes:
        return self.tabs[path]


class _FS:
    def __init__(self, base, mods):
        self.containers = list(base.containers) + mods
        self.index = dict(base.index)
        for c in mods:
            for p in c.files:
                self.index[p] = (c, c.files[p])

    def read(self, path):
        c, _ = self.index[path]
        return c.read(path)


@pytest.mark.game
def test_two_mods_that_add_stages_both_show(paks):
    """Two mods made apart from each other, each replacing the menu tables to add a stage (their
    names appended in different orders): the tables we write hold both stages and ours."""
    from stagegen.build.tables import T_LOCATIONS, T_TRACKS, Package, Table, build_tables
    from stagegen.extract.iostore import base_game_fs

    base = base_game_fs(paks)
    lvl = "WalesS4HafrenSouth"
    a, _ = build_tables(base, [{"level": lvl, "name": "ModAStage", "display": "A"}])
    b, _ = build_tables(base, [{"level": lvl, "name": "ModBStage", "display": "B"}])
    fs = _FS(base, [_Mod("pakchunk99-b_P", b), _Mod("zz_a_registry_99_P", a)])  # load order: a wins
    out, notes = build_tables(fs, [{"level": lvl, "name": "OurStage", "display": "Ours"}])
    assert any("from pakchunk99-b_P" in n for n in notes), notes
    tr = Table(Package(out[T_TRACKS]))
    names = {n for n, _ in tr.rows}
    assert {"ModAStage", "ModBStage", "OurStage"} <= names
    lo = Table(Package(out[T_LOCATIONS]))
    wales = dict(lo.handle_arrays(lo.row("Wales")))["Tracks"]
    assert {"ModAStage", "ModBStage", "OurStage"} <= set(wales)
    assert len(wales) == len(set(wales))
    # the merged row of mod B means the same as in mod B
    src = Table(Package(b[T_TRACKS]))
    assert tr.handles(tr.row("ModBStage"), "TracksVariants") == src.handles(src.row("ModBStage"), "TracksVariants")
