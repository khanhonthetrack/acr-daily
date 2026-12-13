"""A pace-notes stage's start and finish lines are put on its first and last pieces (build/gates.py)."""
import pytest

from stagegen.build.gates import gate_plan

# Bollene, notes making a 613 m stage: first piece 0-57 m, generated 57-454 m, last piece 454-613 m (source 18472-18632)
BOLLENE = {"start": (78.0, 174.0), "finish": (18166.0, 18282.0), "spawn": 0.0, "L": 18632.0}
RANGES = [(0.0, 57.0), (57.0, 454.0), (454.0, 613.0)]


def test_start_line_onto_the_first_piece():
    f = gate_plan(BOLLENE, RANGES)
    assert f(174.0) == pytest.approx(47.0)  # the line 10 m before the generated road
    assert 8.0 <= f(78.0) < f(168.0) < f(174.0)  # the target point and trigger before it, in order, past the spawn


def test_finish_lines_onto_the_last_piece():
    f = gate_plan(BOLLENE, RANGES)
    assert f(18166.0) == pytest.approx(464.0)
    assert f(18282.0) == pytest.approx(613.0 - 60.0)


def test_lines_the_pieces_hold_stay():
    # Munster: start 194-402 inside the first piece (0-421), finish 10441-10687 partly before the last (10628-)
    st = {"start": (194.0, 402.0), "finish": (10441.0, 10687.0), "spawn": 0.0, "L": 10891.0}
    f = gate_plan(st, [(0.0, 421.0), (421.0, 747.0), (747.0, 1010.0)])
    assert f(402.0) is None and f(194.0) is None
    assert f(10441.0) == pytest.approx(1010.0 - 263.0 + 10.0)
    assert f(10687.0) == pytest.approx(1010.0 - 60.0)  # its group with it, in order, 60 m before the end


def test_lines_the_pieces_hold_stay_splits_move():
    # Hafren North: start and finish on the kept pieces; its split at 448 m (past the first piece) onto the new road
    st = {"start": (158.0, 198.0), "finish": (11748.0, 11748.0), "spawn": 0.0, "L": 12056.0}
    plan = gate_plan(st, [(0.0, 267.0), (267.0, 751.0), (751.0, 1143.0)])
    assert plan(198.0) is None and plan(11748.0) is None and plan(230.0) is None
    finish_new = 751.0 + (11748.0 - (12056.0 - (1143.0 - 751.0)))
    assert 198.0 + 15 <= plan(448.0) <= finish_new - 15
    assert gate_plan(None, RANGES) is None


def test_finish_onto_a_short_last_piece():
    # Fredriksberg (C10): the last piece 59 m (583..642), its finish 12264 m, 530 m before the level's end
    st = {"start": None, "finish": (12264.3, 12264.3), "spawn": None, "L": 12794.0}
    plan = gate_plan(st, [(0.0, 121.4), (121.4, 583.4), (583.4, 642.0)])
    assert plan is not None
    s = plan(12264.3)
    assert 583.4 < s <= 642.0 - 25.0


def test_splits_spread_over_the_generated_road_in_order():
    # Bollene C14: start line 174 -> 47, finish 18166 -> 625 (18282 -> 715); splits 1774 .. 15112 between them
    st = {"start": (78.0, 174.0), "finish": (18166.2, 18282.2), "spawn": None, "L": 18632.0}
    plan = gate_plan(st, [(0.0, 57.0), (57.0, 614.6), (614.6, 775.0)])
    news = [plan(s) for s in (1774.0, 4579.0, 9475.0, 11977.0, 15112.0)]
    assert all(n is not None for n in news)
    assert news == sorted(news)
    assert plan(174.0) + 15 <= news[0] and news[-1] <= plan(18166.2) - 15
    assert plan(9475.0, "BC_StartSequenceTrigger_C") is None   # (another variant's start: not a split)


def test_the_lines_gantries_go_with_them():
    # what the driver sees as the start and the finish: Elatia's gantries 2 m past a finish line and between its two
    # lines go with them; one at a line a piece holds, or far from any line, is not moved (12 Dec 2026)
    f = gate_plan(BOLLENE, RANGES)
    g = "BC_GantryMonteCarlo_C"
    assert f(174.0, g) == pytest.approx(f(174.0))         # the start line's gantry, on the start line
    assert f(18166.0) < f(18168.0, g) < f(18166.0) + 3  # 2 m past the first finish line: just past it
    assert f(18166.0) < f(18220.0, g) < f(18282.0)       # between the two finish lines: between them
    assert f(18320.0, g) is None                          # the stop control's, 38 m past: the last piece holds it
    assert f(9000.0, g) is None
    st = {"start": (194.0, 402.0), "finish": (10441.0, 10687.0), "spawn": 0.0, "L": 10891.0}
    held = gate_plan(st, [(0.0, 421.0), (421.0, 747.0), (747.0, 1010.0)])
    assert held(400.0, g) is None                         # Munster's start, on the first piece: stays with it


def test_the_stop_controls_cars_and_marshals_near_a_moved_finish():
    # (Elatia, 13 Dec 2026: an SUV and a motorhome on the road 10 m from the moved finish, marshals on it)
    from stagegen.build.gates import STOP_CROWD_LAT_M, STOP_VEHICLE_LAT_M, stop_clear_lateral
    for kind in ("BC_SuvA_C", "BC_MotorhomeA_C", "BC_StationWagonA_C", "BC_SedanB_C", "BC_VanA_C", "BC_MpvA_C",
                 "BC_HatchbackA_C", "BC_SecurityCarA_C", "BC_TractorA_C", "BC_Ambulance_C", "BC_MediaVan_C"):
        assert stop_clear_lateral(kind) == STOP_VEHICLE_LAT_M, kind
    assert stop_clear_lateral("BC_CrowdSystemSpawnerBakedActor_C") == STOP_CROWD_LAT_M
    for kind in ("BC_GantryGreece_C", "RaceSector", "BC_JunctionDirectionSign_C", "StaticMeshActor", "BC_BushA_C",
                 "BC_PostRaceCamera_C", "SuvA"):
        assert stop_clear_lateral(kind) is None, kind
