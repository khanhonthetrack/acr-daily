"""A mod's versioned packages (JAnVi Sim Tech's stages) are left out, not a failed build (ACR DAILY 13 Dec 2026)."""
import struct

import pytest

from stagegen.build import tables
from stagegen.build.tables import top_readable
from stagegen.extract.zen import Package, VersionedPackage, is_versioned

T = "acr/Content/Data/Database/Main/TrackSelection/DT_Tracks.uasset"


class C:
    def __init__(self, name, data):
        self.utoc = f"D:/Paks/~mods/{name}.utoc"
        self.files = {T: 0}
        self._data = data

    def read(self, path):
        return self._data


class FS:
    def __init__(self, *cs):
        self.containers = list(cs)


VERSIONED = struct.pack("<I", 1) + bytes(60)
PLAIN = struct.pack("<I", 0) + b"rows"


def test_versioned_is_a_value_error_too():
    assert is_versioned(VERSIONED) and not is_versioned(PLAIN)
    with pytest.raises(ValueError):  # (tables._merge_mods leaves out a mod's copy that raises one)
        Package(VERSIONED)
    with pytest.raises(NotImplementedError):  # (as before, for anything that caught that)
        Package(VERSIONED)
    assert issubclass(VersionedPackage, ValueError)


BROKEN = struct.pack("<I", 0) + b"broken"


@pytest.fixture
def reads(monkeypatch):
    """Tables without a game: a copy is its bytes, and BROKEN's rows can't be told apart."""

    def table(data):
        if data.startswith(BROKEN):
            raise ValueError("only 60 of 70 rows found")
        return data

    monkeypatch.setattr(tables, "Package", lambda data: data)
    monkeypatch.setattr(tables, "Table", table)


def test_the_last_readable_copy_is_used(reads):
    game, app_list, janvi = C("pakchunk0", PLAIN), C("zz_acrdaily_stagelist_999_P", PLAIN + b"+app"), C("zz_janvi_P", VERSIONED)
    c, data, notes = top_readable(FS(game, janvi, app_list), T)
    assert c is app_list and notes == []  # (the app's list over JAnVi's: nothing left out)
    c, data, notes = top_readable(FS(game, app_list, janvi), T)
    assert c is app_list and data == PLAIN + b"+app"
    assert notes == ["DT_Tracks of zz_janvi_P.utoc not read (a versioned package): its rows left out"]
    with pytest.raises(ValueError):
        top_readable(FS(janvi), T)


def test_a_copy_whose_rows_cannot_be_told_apart_is_left_out(reads):
    """On top of the others, it stopped every licence stage: "only 60 of 70 rows found" (ACR DAILY 31 Dec 2026)."""
    game, app_list, mod = C("pakchunk0", PLAIN), C("zz_acrdaily_stagelist_999_P", PLAIN + b"+app"), C("zz_mod_P", BROKEN)
    c, data, notes = top_readable(FS(game, app_list, mod), T)
    assert c is app_list and data == PLAIN + b"+app"
    assert notes == ["DT_Tracks of zz_mod_P.utoc not read (only 60 of 70 rows found): its rows left out"]
    with pytest.raises(ValueError, match="only 60 of 70 rows found"):  # (nothing to fall back to: the reason is kept)
        top_readable(FS(mod), T)
