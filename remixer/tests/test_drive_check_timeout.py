# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""The drive check after a build never keeps the build from ending."""

import time

from stagegen import cli


def test_slow_drive_check_is_skipped(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_drive_check_lines", lambda d: time.sleep(30) or ["never"])
    t0 = time.perf_counter()
    cli._print_drive_check(["out/x.utoc"], timeout=0.3)
    assert time.perf_counter() - t0 < 5.0
    assert "DRIVE CHECK SKIPPED" in capsys.readouterr().out


def test_failing_drive_check_is_reported(monkeypatch, capsys):
    def boom(d):
        raise SystemExit("expected one .utoc in out, found 2")

    monkeypatch.setattr(cli, "_drive_check_lines", boom)
    cli._print_drive_check(["out/x.utoc"], timeout=5.0)
    assert "DRIVE CHECK FAILED: SystemExit" in capsys.readouterr().out


def test_drive_check_lines_are_printed(monkeypatch, capsys):
    monkeypatch.setattr(cli, "_drive_check_lines", lambda d: ["forward: holes: none"])
    cli._print_drive_check(["out/x.utoc"], timeout=5.0)
    assert "check: drive: forward: holes: none" in capsys.readouterr().out
