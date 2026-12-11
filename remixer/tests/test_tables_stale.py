# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Our menu tables copy other mods' menu rows: they are stale when those mods change."""

import json

from stagegen.build.tables import TABLE_SOURCES, TABLES_PAK, table_sources, tables_stale


def _paks(tmp_path):
    (tmp_path / "~mods").mkdir()
    return str(tmp_path)


def test_no_tables_installed_is_never_stale(tmp_path):
    assert not tables_stale(_paks(tmp_path))


def test_tables_without_a_record_are_stale(tmp_path):
    # written by a version that didn't record its sources: rewrite once
    paks = _paks(tmp_path)
    (tmp_path / "~mods" / (TABLES_PAK + ".utoc")).write_bytes(b"")
    assert tables_stale(paks)


def test_record_matching_the_mods_is_fresh_and_a_change_is_not(tmp_path):
    paks = _paks(tmp_path)
    mods = tmp_path / "~mods"
    (mods / (TABLES_PAK + ".utoc")).write_bytes(b"")
    (mods / "other_mod_P.utoc").write_bytes(b"not a container")  # unreadable: not a table source
    assert table_sources(paks) == []
    (mods / (TABLES_PAK + TABLE_SOURCES)).write_text(json.dumps(table_sources(paks)))
    assert not tables_stale(paks)
    # a table mod that was there when ours were written is gone (removed or renamed)
    (mods / (TABLES_PAK + TABLE_SOURCES)).write_text(json.dumps([["pakchunk99-WrcgTables_P.utoc", 1, 2]]))
    assert tables_stale(paks)
