# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""Names of a level's runtime virtual textures (Alsace uses the stage part only)."""

from __future__ import annotations

from stagegen.build.wp import _is_rvt, _level_tags


def test_level_tags():
    assert _level_tags("AlsaceS4Saverne") == ["AlsaceS4Saverne", "Saverne"]
    assert _level_tags("MonteCarloS1Bollene") == ["MonteCarloS1Bollene", "Bollene"]
    assert _level_tags("odd") == ["odd"]


def test_rvt_by_either_name():
    assert _is_rvt("/Game/Environments/AlsaceS4Saverne/VirtualTexture/RVT_Saverne", "AlsaceS4Saverne")
    assert _is_rvt("/Game/Environments/GreeceS3Elatia/VirtualTextures/RVT_GreeceS3Elatia", "GreeceS3Elatia")
    assert not _is_rvt("/Game/Environments/AlsaceS4Saverne/VirtualTexture/SVT_Saverne", "AlsaceS4Saverne")
