# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The game's ~mods folder: created when missing, a stray file moved aside (issue #2)."""

from __future__ import annotations

import os

from stagegen.cli import ensure_mods_dir


def test_missing_folder_is_created(tmp_path):
    mods = tmp_path / "Paks" / "~mods"
    ensure_mods_dir(str(mods))
    assert mods.is_dir()


def test_existing_folder_is_kept(tmp_path):
    mods = tmp_path / "~mods"
    mods.mkdir()
    (mods / "other_mod.pak").write_bytes(b"x")
    ensure_mods_dir(str(mods))
    assert (mods / "other_mod.pak").read_bytes() == b"x"


def test_stray_file_from_an_earlier_install_is_moved_aside(tmp_path):
    mods = tmp_path / "~mods"
    mods.write_text('{"name": "leftover"}')
    ensure_mods_dir(str(mods))
    assert mods.is_dir()
    assert (tmp_path / "~mods.broken").read_text() == '{"name": "leftover"}'
    # a second leftover does not overwrite the first
    os.rmdir(mods)
    mods.write_text("again")
    ensure_mods_dir(str(mods))
    assert (tmp_path / "~mods.broken2").read_text() == "again"
