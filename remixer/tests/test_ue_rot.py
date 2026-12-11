# SPDX-FileCopyrightText: 2026 hiro98 (vale981) and the ACR Remixer contributors
# SPDX-License-Identifier: GPL-3.0-or-later

"""UE rotator convention (FRotationTranslationMatrix, row vectors)."""

from __future__ import annotations

import numpy as np

from stagegen.build.wp import _ue_rot


def test_yaw_turns_x_towards_y():
    assert np.allclose(np.array([1.0, 0, 0]) @ _ue_rot([0, 90, 0]), [0, 1, 0])


def test_pitch_lifts_x():
    assert np.allclose(np.array([1.0, 0, 0]) @ _ue_rot([90, 0, 0]), [0, 0, 1])


def test_orthonormal_and_identity():
    M = _ue_rot([12.0, -73.0, 5.5])
    assert np.allclose(M @ M.T, np.eye(3))
    assert np.allclose(_ue_rot(None), np.eye(3))
