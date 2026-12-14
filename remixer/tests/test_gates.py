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


def test_a_finish_groups_one_gantry_over_the_line_the_clock_stops_at():
    # (Saverne, 13 Dec 2026: finish lines at 9180 and 9240 m, its one gantry over the second; the clock stops at the
    # first: the arch stood 60 m after the finish)
    st = {"start": (36.0, 262.0), "finish": (9180.3, 9240.3), "spawn": None, "L": 9504.3, "gantries": [9240.3]}
    ranges = [(0.0, 284.0), (284.0, 804.0), (804.0, 1106.0)]
    f = gate_plan(st, ranges)
    assert f(9180.3) == pytest.approx(814.0)
    assert f(9240.3, "BC_GantryAlsace_C") == pytest.approx(814.0)  # over the first line
    assert f(9240.3) == pytest.approx(874.0)  # the second line itself where it was put
    # a gantry already over the first line (Elatia: +2 m, its stop control's at +112): each goes with its line
    st2 = dict(st, finish=(11832.0, 11946.0), L=12200.0, gantries=[11834.0, 11944.0])
    f2 = gate_plan(st2, [(0.0, 284.0), (284.0, 804.0), (804.0, 1072.0)])
    assert f2(11834.0, "BC_GantryGreece_C") == pytest.approx(f2(11832.0) + 2.0)
    assert f2(11944.0, "BC_GantryGreece_C") > f2(11834.0, "BC_GantryGreece_C") + 50
    # no gantry known (Munster's and Bollene's are meshes): as before
    st3 = dict(st, gantries=[])
    assert gate_plan(st3, ranges)(9240.3, "StaticMeshActor (Gantry)") == pytest.approx(874.0)


def test_saverne_forward_finish_arch_by_its_class():
    # (13 Dec 2026: Saverne's forward finish arch is a BC_GantryAlsace named StaticMeshActor_UAID_..., at 9180 m; the
    # 9240 m one is the reversed stage's start arch, hidden driving forward. Both known: each with its line)
    from stagegen.build.gates import class_leaf, kind_with_class

    class E:
        def __init__(self, cls):
            self.class_index = cls

    class P:
        exports = [E((2 << 62) | (1 << 32) | 7), E((1 << 62) | 5), E((2 << 62) | (0 << 32))]

    names = ["/Game/Data/Marshals/Blueprints/BC_Marshal", "/Game/Props/RallyProps/Gantries/BC_GantryAlsace"]
    assert class_leaf(P, 0, names) == "BC_GantryAlsace"
    assert class_leaf(P, 1, names) == "" and class_leaf(P, 9, names) == ""
    assert kind_with_class("StaticMeshActor", P, 0, names) == "BC_GantryAlsace_C"
    assert kind_with_class("StaticMeshActor", P, 2, names) == "StaticMeshActor"  # (a marshal stays one)
    assert kind_with_class("BC_GantryWales_C", P, 2, names) == "BC_GantryWales_C"
    st = {"start": (36.0, 262.0), "finish": (9180.3, 9240.3), "spawn": None, "L": 9504.3, "gantries": [9180.3, 9240.3]}
    f = gate_plan(st, [(0.0, 284.0), (284.0, 804.0), (804.0, 1106.0)])
    assert f(9180.3, "BC_GantryAlsace_C") == pytest.approx(f(9180.3)) == pytest.approx(814.0)  # on the clock's line
    assert f(9240.3, "BC_GantryAlsace_C") == pytest.approx(874.0)  # the reverse's start arch with its own line


def test_a_remixed_stages_splits_in_order_on_its_road():
    # (the REMIX daily of 12 Dec 2026: Fredriksberg seed 716978, pieces 0-1212, 5439-6299, 4559-5368r, 6996-7427r,
    # 11495-12794; its splits at 2330, 4866, 7418-7430 and 10022 m, the first 8 km from the new road, the second on a
    # piece driven backwards: the clock never stopped)
    st = {"start": (130.0, 374.0), "finish": (12264.0, 12264.0), "spawn": None, "L": 12794.3, "gantries": []}
    ranges = [(0.0, 1212.0), (1212.0, 2071.2), (2071.2, 2879.9), (2879.9, 3311.0), (3311.0, 4610.1)]
    f = gate_plan(st, ranges)
    assert f(374.0) is None and f(130.0) is None  # (the start, on the first piece: as it was)
    assert f(12264.0) is None  # (the finish, on the last piece: as it was)
    splits = [f(s) for s in (2330.0, 4866.0, 7418.0, 7430.0, 10022.0)]
    assert all(s is not None for s in splits)
    assert splits == sorted(splits) and 374.0 + 15 <= splits[0] and splits[-1] <= 3311.0 + (12264.0 - 11495.0) - 15


def test_a_licence_tests_lines_at_the_ends_of_its_road():
    # (13 Dec 2026: the whole stage timed by the game's clock. Saverne: the forward start line at 112 m, the reversed
    # stage's finish at 262 m in the same group; the first piece ends at 284 m, the last starts at 804 m)
    st = {"start": (36.0, 262.0), "start_line": 112.0, "finish": (9180.3, 9240.3), "spawn": None, "L": 9504.3,
          "gantries": [9180.3, 9240.3]}
    ranges = [(0.0, 284.0), (284.0, 804.0), (804.0, 1106.0)]
    held = gate_plan(st, ranges)
    assert held(112.0) is None  # (not forced: the first piece holds the start, as before)
    f = gate_plan(st, ranges, force=True)
    assert f(112.0) == pytest.approx(274.0)  # the forward start line 10 m before the road
    assert f(36.0) < f(112.0)  # the target point before it, in order
    assert f(262.0) == pytest.approx(274.0 + 150.0)  # (the reversed stage's finish: as far after it)
    assert f(9180.3) == pytest.approx(814.0)  # the finish 10 m after the road
    # a group whose last line is the forward one (Hafren South: 242 m), its first piece ending at 400 m
    st2 = {"start": (116.0, 242.0), "start_line": 242.0, "finish": (5286.0, 5286.0), "spawn": 20.0, "L": 5592.0}
    f2 = gate_plan(st2, [(0.0, 400.0), (400.0, 800.0), (800.0, 1100.0)], force=True)
    assert f2(242.0) == pytest.approx(390.0) and f2(116.0) == pytest.approx(390.0 - 126.0)
    # no forward line known: the group's last, as before
    st3 = dict(st2, start_line=None)
    assert gate_plan(st3, [(0.0, 400.0), (400.0, 800.0), (800.0, 1100.0)], force=True)(242.0) == pytest.approx(390.0)


def test_a_licence_tests_stop_control_after_its_finish():
    # (13 Dec 2026, the user: "SERVICE PARK IS TOO CLOSE TO THE FINISH. SO EVERYONE GETS A PENALTY!!" Left with the last
    # piece, Bollene's stop trigger (18456 m, 16 m before that piece) was before the moved finish: the stage ended as the
    # line was crossed; Elatia's (4 m before) too: the stage never ended)
    stop = {"trigger": 18456.0, "lo": 18456.0, "hi": 18480.0}
    st = dict(BOLLENE, gantries=[18166.0], stop=stop)
    ranges = [(0.0, 57.0), (57.0, 327.0), (327.0, 487.0)]
    f = gate_plan(st, ranges, force=True)
    fin = f(18166.0)
    assert fin == pytest.approx(337.0)
    trig = f(18456.0, "BC_EndSequenceTrigger_C")
    assert trig == pytest.approx(487.0 - 40.0)  # as far as the road allows (the real stage's 290 m: no room)
    assert trig - fin >= 100.0
    assert f(18480.0, "BC_PostRaceCamera_C") == pytest.approx(trig + 24.0)  # its camera as far after it
    assert f(18456.0) is None  # (a RaceSector there is no stop: the finish group's rule only)
    # a long last piece: the real stage's gap (Munster: 350 m; finish 843, road 1400)
    st2 = {"start": (194.0, 402.0), "finish": (10441.0, 10687.0), "spawn": 0.0, "L": 10891.0,
           "stop": {"trigger": 10791.0, "lo": 10773.0, "hi": 10791.0}}
    f2 = gate_plan(st2, [(0.0, 421.0), (421.0, 833.0), (833.0, 1400.0)], force=True)
    assert f2(10791.0, "BC_EndSequenceTrigger_C") - f2(10441.0) == pytest.approx(350.0)
    # the arch over the stop goes with it (Elatia's at +4 m)
    st3 = dict(st2, gantries=[10795.0], stop=dict(st2["stop"], hi=10795.0))  # (timing_stations: the arch in its group)
    assert gate_plan(st3, [(0.0, 421.0), (421.0, 833.0), (833.0, 1400.0)], force=True)(10795.0, "BC_GantryAlsace_C") == \
        pytest.approx(f2(10791.0, "BC_EndSequenceTrigger_C") + 4.0)
    # not forced (a REMIX stage): the stop stays with its piece
    assert gate_plan(st2, [(0.0, 421.0), (421.0, 833.0), (833.0, 1400.0)])(10791.0, "BC_EndSequenceTrigger_C") is None


def test_fredriksbergs_finish_piece_long_enough_to_stop_on():
    # (14 Dec 2026: its last piece is 59 m, the stop control came 9 m after the finish line. The piece before it too:
    # 1182 m, the real stage's 148 m to the stop control)
    from types import SimpleNamespace as C
    from stagegen.cli import _finish_cut
    fred = [C(s=s) for s in (0, 121, 494, 11340, 11495, 11612, 12735, 12794)]
    assert _finish_cut(fred) == 5
    elatia = [C(s=s) for s in (0, 68, 389, 11613, 11997, 12049, 12190)]   # (141 m: as before)
    assert _finish_cut(elatia) == 5
    assert _finish_cut([C(s=0), C(s=300), C(s=350)]) == 1   # (never the first piece's)
    stop = {"trigger": 12412.3, "lo": 12412.3, "hi": 12428.3}
    st = {"start": (138.0, 374.0), "start_line": 254.0, "finish": (12264.3, 12264.3), "spawn": None, "L": 12794.3,
          "stop": stop}
    ranges = [(0.0, 121.0), (121.0, 583.4), (583.4, 1765.4)]
    f = gate_plan(st, ranges, force=True)
    fin = f(12264.3)
    assert fin == pytest.approx(593.4)
    assert f(12412.3, "BC_EndSequenceTrigger_C") - fin == pytest.approx(148.0)
    # a split of the level's in that long piece, before its own finish: onto the generated road, before the line
    assert f(12000.0) < fin - 10
    assert f(11000.0) < f(12000.0)   # in order with one before it
