# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-FileCopyrightText: 2026 iceone88
# SPDX-License-Identifier: GPL-3.0-or-later AND MIT

"""Minimal read-only IoStore (.utoc/.ucas) reader for UE 5.x containers (TOC v8).

Only what acr-stagegen needs: list files via the directory index and read a
chunk's bytes (Oodle-compressed blocks are decoded with a locally installed
oo2core DLL through ctypes). Never writes to the game folder.
"""

from __future__ import annotations

import ctypes
import glob
import os
import struct
import threading
import time
import zlib
from dataclasses import dataclass
from contextlib import contextmanager
from functools import lru_cache

MAGIC = b"-==--==--==--==-"

# Oodle 2.9 is needed for UE 5.6 Kraken streams (2.4 cannot decode them).
# ACR_OODLE_DLL overrides; then a real oo2core already on this machine (faster);
# then the open-source shim (oodle_shim: oozextract, MIT), which releases bundle.
_HERE = os.path.dirname(os.path.abspath(__file__))
_BUNDLE = getattr(__import__("sys"), "_MEIPASS", None)
OODLE_CANDIDATES = [
    os.environ.get("ACR_OODLE_DLL", ""),
    r"E:\Sando-Rally-Stage-Export-Tool\bin\retoc\oo2core_9_win64.dll",
    r"E:\_old_exports\bin\retoc\oo2core_9_win64.dll",
    os.path.join(_BUNDLE, "oo2core_shim.dll") if _BUNDLE else "",
    os.path.join(_HERE, "..", "..", "oodle_shim", "target", "release", "oo2core_shim.dll"),
]


_READING = threading.Lock()


@lru_cache(maxsize=1)
def _oodle():
    cands = OODLE_CANDIDATES
    if os.environ.get("ACR_OODLE_DLL") == "shim":  # test the open-source path only
        cands = [p for p in OODLE_CANDIDATES if p.endswith("oo2core_shim.dll")]
    for p in cands:
        if p and os.path.isfile(p):
            dll = ctypes.WinDLL(p)
            f = dll.OodleLZ_Decompress
            f.restype = ctypes.c_int64
            f.argtypes = [
                ctypes.c_void_p,
                ctypes.c_int64,
                ctypes.c_void_p,
                ctypes.c_int64,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_int,
                ctypes.c_void_p,
                ctypes.c_int64,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_void_p,
                ctypes.c_int64,
                ctypes.c_int,
            ]
            return f
    raise RuntimeError("No Oodle decompressor found (build oodle_shim or set ACR_OODLE_DLL)")


def oodle_decompress(src: bytes, raw_size: int) -> bytes:
    out = ctypes.create_string_buffer(raw_size)
    n = _oodle()(src, len(src), out, raw_size, 1, 0, 0, None, 0, None, None, None, 0, 3)
    if n != raw_size:
        raise RuntimeError(f"Oodle decompress failed ({n} != {raw_size})")
    return out.raw


def _u40be(b: bytes) -> int:
    return int.from_bytes(b, "big")


@dataclass
class Block:
    offset: int
    csize: int
    usize: int
    method: int


class Container:
    def __init__(self, utoc_path: str):
        self.utoc = utoc_path
        self.ucas = utoc_path[:-5] + ".ucas"
        with open(utoc_path, "rb") as f:
            d = f.read()
        if d[:16] != MAGIC:
            raise ValueError("not a utoc")
        (self.version,) = struct.unpack_from("<B", d, 16)
        (
            hsize,
            n_entries,
            n_blocks,
            block_entry_size,
            n_methods,
            method_len,
            self.block_size,
            dir_size,
            self.partition_count,
        ) = struct.unpack_from("<9I", d, 20)
        (self.container_id,) = struct.unpack_from("<Q", d, 56)
        self.flags = d[80]
        (n_seeds,) = struct.unpack_from("<I", d, 84)
        (self.partition_size,) = struct.unpack_from("<Q", d, 88)
        (n_noperfect,) = struct.unpack_from("<I", d, 96)
        p = hsize
        self.chunk_ids = [d[p + 12 * i : p + 12 * i + 12] for i in range(n_entries)]
        p += 12 * n_entries
        self.offlen = []
        for i in range(n_entries):
            e = d[p + 10 * i : p + 10 * i + 10]
            self.offlen.append((_u40be(e[:5]), _u40be(e[5:])))
        p += 10 * n_entries
        p += 4 * n_seeds + 4 * n_noperfect
        self.blocks = []
        for i in range(n_blocks):
            e = d[p + 12 * i : p + 12 * i + 12]
            off = int.from_bytes(e[0:5], "little")
            cs = int.from_bytes(e[5:8], "little")
            us = int.from_bytes(e[8:11], "little")
            self.blocks.append(Block(off, cs, us, e[11]))
        p += block_entry_size * n_blocks
        self.methods = ["None"] + [
            d[p + method_len * i : p + method_len * (i + 1)].split(b"\0")[0].decode() for i in range(n_methods)
        ]
        p += method_len * n_methods
        if self.flags & 4:  # signed
            (hs,) = struct.unpack_from("<i", d, p)
            p += 4 + 2 * hs + 20 * n_blocks
        self.files: dict[str, int] = {}
        if self.flags & 8 and dir_size:
            self._read_dir(d[p : p + dir_size])
        self.chunk_index = {cid: i for i, cid in enumerate(self.chunk_ids)}

    def _read_dir(self, d: bytes):
        p = 0

        def fstring():
            nonlocal p
            (n,) = struct.unpack_from("<i", d, p)
            p += 4
            if n >= 0:
                s = d[p : p + n].rstrip(b"\0").decode("latin-1")
                p += n
            else:
                s = d[p : p - 2 * n].decode("utf-16-le").rstrip("\0")
                p += -2 * n
            return s

        mount = fstring()
        (nd,) = struct.unpack_from("<I", d, p)
        p += 4
        dirs = [struct.unpack_from("<4I", d, p + 16 * i) for i in range(nd)]
        p += 16 * nd
        (nf,) = struct.unpack_from("<I", d, p)
        p += 4
        files = [struct.unpack_from("<3I", d, p + 12 * i) for i in range(nf)]
        p += 12 * nf
        (ns,) = struct.unpack_from("<I", d, p)
        p += 4
        strings = [fstring() for _ in range(ns)]
        NONE = 0xFFFFFFFF
        stack = [(0, mount.lstrip("/").replace("../../../", ""))]
        while stack:
            di, path = stack.pop()
            name, child, sib, ffile = dirs[di]
            here = path if name == NONE else f"{path}{strings[name]}/"
            fi = ffile
            while fi != NONE:
                fn, nxt, user = files[fi]
                self.files[here + strings[fn]] = user
                fi = nxt
            if child != NONE:
                stack.append((child, here))
            if sib != NONE:
                stack.append((sib, path))

    keep_open = False  # (the base game's, GameFS of base_game_fs: opened once, not for every read)
    _file = None

    @contextmanager
    def _opened(self):
        """The .ucas to read from, for one reader at a time when it is kept open. Opening and closing the game's large
        containers for every one of a build's 2,000 reads cost 9 s (15 Dec 2026)."""
        if not self.keep_open:
            with open(self.ucas, "rb") as f:
                yield f
            return
        with _READING:
            if self._file is None:
                self._file = open(self.ucas, "rb")
            yield self._file

    def read_entry(self, idx: int) -> bytes:
        off, length = self.offlen[idx]
        bs = self.block_size
        first, last = off // bs, (off + length - 1) // bs
        parts = []
        with self._opened() as f:
            for bi in range(first, last + 1):
                b = self.blocks[bi]
                f.seek(b.offset)
                raw = f.read((b.csize + 15) & ~15)[: b.csize]
                m = self.methods[b.method]
                if m == "None":
                    decoded = raw[: b.usize]
                elif m.lower() == "oodle":
                    decoded = oodle_decompress(raw, b.usize)
                elif m.lower() == "zlib":
                    try:
                        decoded = zlib.decompress(raw)
                    except zlib.error as exc:
                        raise RuntimeError(f"Zlib decompress failed for block {bi} in {self.utoc}: {exc}") from exc
                    if len(decoded) != b.usize:
                        raise RuntimeError(
                            f"Zlib decompressed-size mismatch for block {bi} in {self.utoc} "
                            f"({len(decoded)} != {b.usize})"
                        )
                elif m.lower() == "gzip":
                    try:
                        decoded = zlib.decompress(raw, wbits=16 + zlib.MAX_WBITS)
                    except zlib.error as exc:
                        raise RuntimeError(f"Gzip decompress failed for block {bi} in {self.utoc}: {exc}") from exc
                else:
                    raise RuntimeError(f"unsupported compression {m}")
                if len(decoded) != b.usize:
                    raise RuntimeError(
                        f"decompressed-size mismatch for block {bi} in {self.utoc} ({len(decoded)} != {b.usize})"
                    )
                parts.append(decoded)
        data = b"".join(parts)
        start = off - first * bs
        return data[start : start + length]

    def read(self, path: str) -> bytes:
        return self.read_entry(self.files[path])


def pak_order(utoc: str) -> int:
    """The game's load order of a container among those in one folder (higher wins), as Unreal's
    pak loader works it out from the name: <name>_P gets 100, <name>_<N>_P gets (N + 1) * 100,
    so a mod named ..._99_P overrides one named ..._9_P; others 0."""
    stem = os.path.basename(utoc).rsplit(".", 1)[0]
    if not stem.endswith("_P"):
        return 0
    parts = stem[:-2].rsplit("_", 1)
    n = int(parts[1]) if len(parts) == 2 and parts[1].isdigit() else 0
    return (n + 1) * 100 if n >= 1 else 100


def mod_containers(paks_dir: str) -> list[str]:
    """The .utoc of the mods in ~mods, in the game's load order (pak_order, then name), without
    our own generated containers (never read back as source data)."""
    return sorted(
        (p for p in glob.glob(os.path.join(paks_dir, "~mods", "*.utoc")) if "_Stagegen_" not in os.path.basename(p)),
        key=lambda p: (pak_order(p), os.path.basename(p).lower()),
    )


@lru_cache(maxsize=512)
def _container(utoc: str, _mtime: float, _size: int) -> Container:
    """A container's index, read once as long as its file stays the same (a build opens the game twice: without its
    mods, then with them)."""
    return Container(utoc)


def _mods_now(paks_dir: str) -> list[Container]:
    """The mods' containers. The stage list among them is rewritten whenever a stage is installed, also while another is
    still being built: a file gone or half written is looked for again for a few seconds, then left out."""
    for k in range(20):
        out, again = [], False
        for p in mod_containers(paks_dir):
            try:
                out.append(_container(p, os.path.getmtime(p), os.path.getsize(p)))
            except (OSError, ValueError, struct.error, IndexError):
                if os.path.exists(p) and k == 19:
                    raise
                again = True
        if not again:
            return out
        time.sleep(0.25)
    return out


class GameFS:
    """All containers of an install, base game first, mods last (mods override), the mods in
    the game's load order (pak_order, then name)."""

    def __init__(self, paks_dir: str, include_mods: bool = False):
        paths = sorted(glob.glob(os.path.join(paks_dir, "*.utoc")))
        self.containers = [_container(p, os.path.getmtime(p), os.path.getsize(p)) for p in paths]
        if include_mods:
            self.containers += _mods_now(paks_dir)
        self.index: dict[str, tuple[Container, int]] = {}
        self.by_chunk: dict[bytes, tuple[Container, int]] = {}
        for c in self.containers:
            for fpath, i in c.files.items():
                self.index[fpath] = (c, i)
            for cid, i in c.chunk_index.items():
                self.by_chunk[cid] = (c, i)

    def find(self, substr: str) -> list[str]:
        s = substr.lower()
        return sorted(p for p in self.index if s in p.lower())

    def read(self, path: str) -> bytes:
        c, i = self.index[path]
        return c.read_entry(i)


@lru_cache(maxsize=4)
def _base_game_fs(paks_dir: str) -> GameFS:
    fs = GameFS(paks_dir, include_mods=False)
    for c in fs.containers:
        c.keep_open = True
    return fs


def base_game_fs(paks_dir: str) -> GameFS:
    """The base game's containers, opened once per process (they don't change
    while the program runs; with mods, use GameFS(..., include_mods=True)
    directly, since installing a stage changes ~mods)."""
    return _base_game_fs(os.path.normcase(os.path.abspath(paks_dir)))
