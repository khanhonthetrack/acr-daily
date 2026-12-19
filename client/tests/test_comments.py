"""A comment on a run (commentui.py, server/src/comments.js): offered once a daily's counted run or a league stage is on
the server (never a time trial run), in a card under the timer with DRIVE on the other daily; the box, its bar stopped
once it's used; sending it (a league stage's after its result); shown on the timing sheets."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from acr_daily import api as api_mod, commentui, nextcard  # noqa: E402
from acr_daily.app import App  # noqa: E402
from acr_daily.commentui import MAX, with_comment  # noqa: E402

DAY = '2026-11-15'
SYNC = dict(side_effect=lambda target, daemon: mock.Mock(start=target))   # threads run at once


def tk_root():
    import tkinter as tk
    try:
        root = tk.Tk()
    except tk.TclError:
        raise unittest.SkipTest('no display')
    root.withdraw()
    return root


def bare_app():
    a = App.__new__(App)
    a.root, a.api, a.sub_l = mock.Mock(), mock.Mock(), mock.Mock()
    a.later = []
    a.root.after.side_effect = lambda ms, fn: a.later.append(fn)
    a.s = {'steamId': '7', 'token': 't' * 64, 'name': 'me'}
    a.dailies = {1: {'ch': {'id': DAY + '/1', 'date': DAY, 'slot': 1, 'stageName': 'Peïra Cava', 'car': 'C'},
                     'board': {'entries': []}}}
    a._tt = {2: {'ch': {'id': 'tt:2026-11-09/2', 'stageName': 'Sweet Lamb'}}}   # (App.tt reads it)
    a.refresh_board, a.refresh_credits, a.refresh_tt_board = mock.Mock(), mock.Mock(), mock.Mock()
    a._next_pending = set()
    return a


def run_ui(a):
    while a.later:
        a.later.pop(0)()


class Cell(unittest.TestCase):
    def test_the_driver_cell_with_their_comment(self):
        self.assertEqual(with_comment('Ann', None), 'Ann')
        self.assertEqual(with_comment('Ann', 'Lost the rear\n in the hairpin'), 'Ann   “Lost the rear in the hairpin”')
        long = with_comment('Ann', 'x' * 100)
        self.assertTrue(long.endswith('x…”') and len(long) == len('Ann   “') + commentui.CELL + 1, long)


class Api(unittest.TestCase):
    def test_the_calls(self):
        a = api_mod.Api.__new__(api_mod.Api)
        with mock.patch.object(api_mod.Api, '_req', return_value={'comment': None}) as req:
            a.comment(DAY + '/1', 'Clean run')
            req.assert_called_with('POST', '/api/comments', {'on': DAY + '/1', 'text': 'Clean run'}, auth=True)
        with mock.patch.object(api_mod.Api, '_req', return_value={'comments': {'event:3/0': 'GG'}}) as req:
            self.assertEqual(a.my_comments(['event:3/0', 'tt:2026-11-09/1']), {'event:3/0': 'GG'})
            self.assertEqual(req.call_args.args[1], '/api/comments/mine?on=event%3A3%2F0%2Ctt%3A2026-11-09%2F1')


class Offers(unittest.TestCase):
    """Offered once the run is on the server: a daily's counted run (a time or a DNF), a time trial run, a league stage
    (or the DNF it ended on); never a practice run."""

    def submit(self, a, answer, result=None):
        a.api.submit.return_value = answer
        with mock.patch('acr_daily.app.settings.append_result'), mock.patch('acr_daily.app.threading.Thread', **SYNC):
            a.on_result(result or {'challengeId': DAY + '/1'})
            run_ui(a)

    def test_a_dailys_counted_run(self):
        a = bare_app()
        self.submit(a, {'ok': True, 'counted': True, 'status': 'finished', 'totalMs': 201456, 'rank': 3})
        self.assertEqual(a.comment_offer, {'on': DAY + '/1', 'what': 'SS1 · Peïra Cava · 3:21.456', 'kind': 'daily', 'short': 'SS1'})
        a.comment_offer = None
        self.submit(a, {'ok': True, 'counted': True, 'status': 'dnf', 'reason': 'retired'})
        self.assertEqual(a.comment_offer['what'], 'SS1 · Peïra Cava · DNF')

    def test_not_a_practice_run_nor_one_the_server_refused(self):
        a = bare_app()
        self.submit(a, {'ok': True, 'counted': False, 'status': 'finished', 'totalMs': 199000})
        self.assertIsNone(a.comment_offer)
        a.api.submit.side_effect = api_mod.ApiError('invalid run', 422)
        self.submit(a, None)
        self.assertIsNone(a.comment_offer)

    def test_no_window_the_questionnaire_waits_on_the_menu(self):
        """The user, 1 Dec 2026: no comment window after the finish, a questionnaire on the menu's pages."""
        from acr_daily import questionnaire
        a = bare_app()
        a.open_comment = mock.Mock()
        self.submit(a, {'ok': True, 'counted': True, 'status': 'finished', 'totalMs': 201456, 'rank': 3})
        a.open_comment.assert_not_called()
        self.assertEqual(a.comment_offer['on'], DAY + '/1')
        self.assertEqual((a.quiz['on'], a.quiz['title']), (DAY + '/1', 'SS1 FINISHED'))
        self.assertIn(a.quiz['q'], [q['id'] for q in questionnaire.pool()])
        self.assertEqual(questionnaire.question_for(DAY + '/1', '7')['id'], a.quiz['q'])

    def test_the_questionnaire_then_the_comment(self):
        """The user, 1 Dec 2026: "There should be a MCQ, AND THEN (by clicking next), write a comment". Nothing sent
        before an answer is picked; NEXT only with one; the comment typed goes with the answer; the box left as it was
        sends no text (a line from before is kept on the server)."""
        from acr_daily import questionnaire
        a = bare_app()
        a.api.comment = mock.Mock(return_value={'comment': {}})
        offer = {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'}
        questionnaire.offer(a, offer)
        q = questionnaire.by_id(a.quiz['q'])
        questionnaire.next_step(a)
        self.assertEqual(a.quiz['step'], 'answer')                   # (no answer yet: not on)
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))        # (nothing picked: nothing sent)
        a.api.comment.assert_not_called()
        questionnaire.pick(a, len(q['a']) - 1)
        questionnaire.next_step(a)
        self.assertEqual(a.quiz['step'], 'comment')
        questionnaire.back(a)
        self.assertEqual(a.quiz['step'], 'answer')
        questionnaire.next_step(a)
        questionnaire.text(a, '  Snow   everywhere,  loved it  ')
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        a.api.comment.assert_called_once_with(DAY + '/1', 'Snow everywhere, loved it', q['id'], len(q['a']) - 1)
        self.assertIsNone(questionnaire.pending(a))
        questionnaire.offer(a, offer)
        self.assertIsNone(questionnaire.pending(a))                  # (answered: not asked again)
        # another run, the box left empty: the answer alone, no text
        a.api.comment.reset_mock()
        questionnaire.offer(a, dict(offer, on=DAY + '/2'))
        questionnaire.pick(a, 0)
        questionnaire.next_step(a)
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        a.api.comment.assert_called_once_with(DAY + '/2', None, mock.ANY, 0)

    def test_the_questionnaire_on_the_pages(self):
        """POST-RACE INTERVIEW as one window of steps (the user, 2 Dec 2026: "question 1 of 3 ... NEXT, the second 2 of
        3 it's record NEXT, 3 of 3 is text message ... press SEND. Instead of having 3 tabs"): no tabs; NEXT once an
        answer is picked; NEXT on the voice step with or without a message; SEND on the last step only; BACK."""
        from acr_daily import ingamekit as k, questionnaire
        a = bare_app()
        questionnaire.offer(a, {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
        kit = {'box': k.box, 'col': k.col, 'row': k.row, 'sp': k.sp, 'size': k.size, 'txt': k.txt, 'edit': k.edit,
               'primary': k.primary, 'quiet': k.quiet, 'btn': k.btn,
               'c': {n: 'FFFFFF' for n in ('WHITE', 'SOFT', 'PANEL', 'PANEL2', 'LINE2', 'ACC', 'BG', 'BAD')}}
        import json
        ids = lambda n: json.dumps(n)
        page = ids(questionnaire.panel(a, kit))
        self.assertIn('POST-RACE INTERVIEW', page)
        self.assertIn('QUESTION  \\u00b7  1 OF 3', page)
        self.assertIn('quiz:pick:0', page)
        for no in ('quiz:tab:', 'quiz:next', 'quiz:send', 'quiz:back', 'quiz:rec', 'quiz.words'):
            self.assertNotIn(no, page)
        self.assertIn('quiz:close', page)
        questionnaire.pick(a, 0)
        self.assertIn('quiz:next', ids(questionnaire.panel(a, kit)))
        questionnaire.next_step(a)
        page = ids(questionnaire.panel(a, kit))
        self.assertIn('VOICE  \\u00b7  2 OF 3', page)
        for want in ('quiz:rec', 'quiz:next', 'quiz:back', 'quiz:close'):   # (NEXT with nothing recorded)
            self.assertIn(want, page)
        self.assertNotIn('quiz:send', page)
        questionnaire.next_step(a)
        page = ids(questionnaire.panel(a, kit))
        self.assertIn('TEXT  \\u00b7  3 OF 3', page)
        for want in ('quiz.words', 'quiz:send', 'quiz:back', 'quiz:close'):
            self.assertIn(want, page)
        self.assertNotIn('quiz:next', page)
        questionnaire.back(a)
        self.assertEqual(a.quiz['tab'], 'voice')
        questionnaire.back(a)
        self.assertEqual((a.quiz['tab'], a.quiz['a']), ('question', 0))   # (the answer kept)

    def test_the_stage_scored_1_to_10(self):
        """The user, 3 Dec 2026: "in the post-race interview ... a question how would you vote this stage from 1 to 10",
        then 4 Dec: "only remixer. Not for daily stages": a remixed stage alone (an event's: above the line; REMIX's, kind
        'hc', the score alone); a daily's interview has none."""
        from acr_daily import ingamekit as k, questionnaire
        import json
        kit = {'box': k.box, 'col': k.col, 'row': k.row, 'sp': k.sp, 'size': k.size, 'txt': k.txt, 'edit': k.edit,
               'primary': k.primary, 'quiet': k.quiet, 'btn': k.btn,
               'c': {n: 'FFFFFF' for n in ('WHITE', 'SOFT', 'PANEL', 'PANEL2', 'LINE2', 'ACC', 'BG', 'BAD')}}
        a = bare_app()
        a.api.comment = mock.Mock(return_value={'comment': {}})
        a.api.stage_vote = mock.Mock(return_value={'score': 8})
        a.flush_leagues = mock.Mock()
        # a daily: no score at all
        questionnaire.offer(a, {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
        self.assertNotIn('quiz:rate:', json.dumps(questionnaire.panel(a, kit)))
        questionnaire.rate(a, 8)
        self.assertIsNone(a.quiz['score'], 'a game stage is never scored')
        questionnaire.later(a)
        a.api.stage_vote.assert_not_called()
        # an event's game stage: the line alone
        a.league_run = {'ev': {'id': 12, 'stages': [{'stageId': 'WalesS1AfonBidnoFullForward'},
                                                    {'stageId': 'SG418302L4500VargasenFullForward'}]}}
        questionnaire.offer(a, {'on': 'event:12/0', 'what': 'SS1', 'kind': 'league', 'short': 'SS1'})
        page = json.dumps(questionnaire.panel(a, kit))
        self.assertNotIn('quiz:rate:', page)
        self.assertIn('quiz.words', page)
        questionnaire.later(a)
        # its remixed stage: the score above the line
        questionnaire.offer(a, {'on': 'event:12/1', 'what': 'SS2', 'kind': 'league', 'short': 'SS2'})
        page = json.dumps(questionnaire.panel(a, kit))
        self.assertIn('quiz:rate:5', page)
        self.assertIn('quiz.words', page)
        questionnaire.rate(a, 5)
        questionnaire.rate(a, 11)                                   # (not a score: kept as it was)
        self.assertEqual(a.quiz['score'], 5)
        questionnaire.rate(a, 5)                                    # (picked again: taken back)
        self.assertIsNone(a.quiz['score'])
        questionnaire.rate(a, 4)
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.later(a)                                  # (LATER: the score still sent, on its own)
        a.api.stage_vote.assert_called_once_with('event:12/1', 4)
        # a score the server refuses (an old server, too late): the line still goes, the interview done
        a.quiz_done = set()
        questionnaire.offer(a, {'on': 'event:12/1', 'what': 'SS2', 'kind': 'league', 'short': 'SS2'})
        a.api.stage_vote.side_effect = Exception('not found')
        questionnaire.rate(a, 7)
        questionnaire.text(a, 'Great jumps')
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        a.api.comment.assert_called_once_with('event:12/1', 'Great jumps', None, None)
        self.assertIsNone(questionnaire.pending(a))
        a.api.stage_vote.side_effect = None
        a.api.comment.reset_mock()
        # REMIX: the score alone, no comment, no voice, no box to type in
        a.api.stage_vote.reset_mock()
        questionnaire.offer(a, {'on': 'hc:2026-12-03', 'what': 'REMIX · DNF', 'kind': 'hc', 'short': 'REMIX'})
        page = json.dumps(questionnaire.panel(a, kit))
        self.assertIn('quiz:rate:3', page)
        for no in ('quiz.words', 'quiz:rec', 'quiz:pick:'):
            self.assertNotIn(no, page)
        self.assertIsNone(questionnaire.hotkey(a))
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        self.assertEqual(a.quiz['err'], 'Score the stage first.')
        questionnaire.rate(a, 9)
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        a.api.stage_vote.assert_called_once_with('hc:2026-12-03', 9)
        a.api.comment.assert_not_called()

    def test_next_on_the_voice_step_stops_a_recording(self):
        from acr_daily import questionnaire
        a = bare_app()
        questionnaire.offer(a, {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
        questionnaire.pick(a, 0)
        questionnaire.next_step(a)
        a._mic = mock.Mock(state='recording')
        questionnaire.next_step(a)
        a._mic.stop.assert_called_once_with()
        self.assertEqual(a.quiz['tab'], 'text')

    def test_offered_at_the_finish_line_sent_once_the_run_is_in(self):
        """The user, 1 Dec 2026: "I didn't see it at the stage, only back in main menu". Offered at the finish line
        (early), answered there; SEND waits until the server has the run (it refuses a comment before), then goes by
        itself when the run's offer comes; that offer keeps what was done."""
        from acr_daily import questionnaire
        a = bare_app()
        a.api.comment = mock.Mock(return_value={'comment': {}})
        offer = {'on': DAY + '/2', 'what': 'SS2 · 4:57.5', 'kind': 'daily', 'short': 'SS2'}
        questionnaire.offer(a, offer, early=True)
        questionnaire.pick(a, 1)
        questionnaire.text(a, 'Stratos!')
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        a.api.comment.assert_not_called()
        self.assertEqual(a.quiz['state'], 'queued')
        self.assertIsNotNone(questionnaire.pending(a))
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.offer(a, dict(offer, what='SS2 · 4:57.531'))
        a.api.comment.assert_called_once_with(DAY + '/2', 'Stratos!', mock.ANY, 1)
        self.assertIsNone(questionnaire.pending(a))

    def test_the_next_stages_interview_does_not_lose_one_answered(self):
        """An event's next stage (a ranked rally's): a new run's interview while the last one is answered and not sent:
        that one is sent."""
        from acr_daily import questionnaire
        a = bare_app()
        a.api.comment = mock.Mock(return_value={'comment': {}})
        a.flush_leagues = mock.Mock()
        questionnaire.offer(a, {'on': 'event:7/0', 'what': 'SS1', 'kind': 'live', 'short': 'SS1'})
        questionnaire.pick(a, 0)
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC), \
                mock.patch('acr_daily.questionnaire._app_ui', return_value=lambda fn, *x: fn(*x)):
            questionnaire.offer(a, {'on': 'event:7/1', 'what': 'SS2', 'kind': 'live', 'short': 'SS2'}, early=True)
        a.api.comment.assert_called_once_with('event:7/0', None, mock.ANY, 0)
        self.assertEqual(a.quiz['on'], 'event:7/1')

    def test_a_ranked_sessions_interviews_after_it(self):
        """#159: no interview in a ranked session's break; once it is over, each stage's, SS1 first."""
        from acr_daily import questionnaire
        a = bare_app()
        run = a.league_run = {'ev': {'id': 7, 'kind': 'live', 'stages': [{}, {}, {}]}, 'no': 0}

        def stage(k, early=False):
            questionnaire.offer(a, {'on': 'event:7/%d' % k, 'what': 'SS%d' % (k + 1), 'kind': 'live',
                                    'short': 'SS%d' % (k + 1)}, early=early)
        stage(0, early=True)
        stage(0)
        self.assertIsNone(questionnaire.pending(a), 'SS1 done, SS2 to come: none in the break')
        stage(1)
        self.assertIsNone(questionnaire.pending(a))
        self.assertEqual([o['on'] for o, _t in a.quiz_held], ['event:7/0', 'event:7/1'])
        self.assertFalse(a.quiz_held[0][0]['_early'], 'the run on the server by now')
        stage(2)                                                   # (the last: the session over)
        self.assertEqual(questionnaire.pending(a)['on'], 'event:7/0')
        self.assertTrue(a.quiz['ready'])
        questionnaire.later(a)
        self.assertEqual(questionnaire.pending(a)['on'], 'event:7/1')
        questionnaire.later(a)
        self.assertEqual(questionnaire.pending(a)['on'], 'event:7/2')
        questionnaire.later(a)
        self.assertIsNone(questionnaire.pending(a))
        self.assertIsNotNone(run)

    def test_a_ranked_dnf_ends_the_wait(self):
        from acr_daily import questionnaire
        a = bare_app()
        a.league_run = {'ev': {'id': 7, 'kind': 'live', 'stages': [{}, {}, {}]}, 'no': 0}
        questionnaire.offer(a, {'on': 'event:7/0', 'what': 'SS1', 'kind': 'live', 'short': 'SS1'})
        questionnaire.offer(a, {'on': 'event:7/1', 'what': 'SS2 · DNF', 'kind': 'live', 'short': 'SS2'})
        self.assertIsNone(questionnaire.pending(a))
        a.league_run['over'] = True                                # (leagueui._league_failed)
        self.assertEqual(questionnaire.pending(a)['on'], 'event:7/0')

    def test_a_ranked_sessions_interviews_off_in_settings(self):
        from acr_daily import questionnaire
        a = bare_app()
        a.s['interview'] = False
        a.league_run = {'ev': {'id': 7, 'kind': 'live', 'stages': [{}, {}]}, 'no': 0}
        questionnaire.offer(a, {'on': 'event:7/0', 'what': 'SS1', 'kind': 'live', 'short': 'SS1'})
        a.league_run['over'] = True
        self.assertIsNone(questionnaire.pending(a))

    def test_over_the_stage_after_the_finish_not_while_driving(self):
        """Over the results screen (the stage overlay), with the line typed in the mod's box (TYPE); never while a run
        is on, nor in WATCH."""
        from acr_daily import ingamekit as k, questionnaire
        import json
        a = bare_app()
        a._on_stage = lambda: True
        a.watch = None
        judge = mock.Mock(state='finished')
        a.dailies = {2: {'judge': judge}}
        kit = {'box': k.box, 'col': k.col, 'row': k.row, 'sp': k.sp, 'size': k.size, 'txt': k.txt, 'edit': k.edit,
               'primary': k.primary, 'quiet': k.quiet, 'btn': k.btn,
               'c': {n: 'FFFFFF' for n in ('WHITE', 'SOFT', 'PANEL', 'PANEL2', 'LINE2', 'ACC', 'BG', 'BAD')}}
        self.assertIsNone(questionnaire.stage_panel(a, kit))           # (nothing to answer)
        questionnaire.offer(a, {'on': DAY + '/2', 'what': 'SS2', 'kind': 'daily', 'short': 'SS2'}, early=True)
        page = json.dumps(questionnaire.stage_panel(a, kit))
        self.assertIn('POST-RACE INTERVIEW', page)
        questionnaire.tab(a, 'text')
        page = json.dumps(questionnaire.stage_panel(a, kit))
        self.assertIn('quiz:type', page)
        self.assertNotIn('quiz.words', page)                          # (no box of the pages' over the stage)
        self.assertEqual(questionnaire.stage_state(a)['text'], '')
        judge.state = 'running'
        self.assertIsNone(questionnaire.stage_panel(a, kit))
        self.assertIsNone(questionnaire.stage_state(a))
        judge.state = 'finished'
        a.watch = mock.Mock(on=True)
        self.assertIsNone(questionnaire.stage_panel(a, kit))

    KIT = None

    def kit(self):
        from acr_daily import ingamekit as k
        return {'box': k.box, 'col': k.col, 'row': k.row, 'sp': k.sp, 'size': k.size, 'txt': k.txt, 'edit': k.edit,
                'primary': k.primary, 'quiet': k.quiet, 'btn': k.btn,
                'c': {n: 'FFFFFF' for n in ('WHITE', 'SOFT', 'PANEL', 'PANEL2', 'LINE2', 'ACC', 'BG', 'BAD')}}

    def test_one_question_for_every_driver_of_a_daily_or_a_ranked_stage(self):
        """The user, 2 Dec 2026: "there is one global mcq for daily 1, global mcq for daily 2. Similar for ranked. Then
        survey makes sense"."""
        from acr_daily import questionnaire
        asked = set()
        for sid in ('76561198000000001', '76561198000000002', '76561198000000003'):
            a = bare_app()
            a.s['steamId'] = sid
            questionnaire.offer(a, {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
            asked.add(a.quiz['q'])
        self.assertEqual(len(asked), 1)
        self.assertEqual(questionnaire.question_for('event:9/2', 'a'), questionnaire.question_for('event:9/2', 'b'))
        ons = [DAY + '/1', DAY + '/2'] + ['event:%d/0' % i for i in range(20)]
        self.assertGreater(len({questionnaire.question_for(on)['id'] for on in ons}), 1)   # (not one for all)

    def test_another_event_gets_the_text_alone(self):
        """The user, 2 Dec 2026: "only daily and ranked get 3 questions. The rest gets only 1 question (text a comment
        about the stage)": no tabs, no question, no voice; the line typed is sent alone."""
        from acr_daily import questionnaire
        import json
        a = bare_app()
        a.api.comment = mock.Mock(return_value={'comment': {}})
        a.flush_leagues = mock.Mock()
        questionnaire.offer(a, {'on': 'event:7/0', 'what': 'Club · SS1', 'kind': 'league', 'short': 'SS1'})
        z = a.quiz
        self.assertEqual((z['full'], z['tab'], z['q']), (False, 'text', None))
        page = json.dumps(questionnaire.panel(a, self.kit()))
        self.assertIn('quiz.words', page)
        for no in ('quiz:tab:', 'quiz:rec', 'quiz:pick', 'POST-RACE INTERVIEW'):
            self.assertNotIn(no, page)
        questionnaire.tab(a, 'voice')
        self.assertEqual(z['tab'], 'text')
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        self.assertEqual(z['err'], 'Write a line first.')   # (a game stage: no score, 4 Dec)
        questionnaire.text(a, 'Tricky jump at the end')
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        a.api.comment.assert_called_once_with('event:7/0', 'Tricky jump at the end', None, None)
        # a ranked stage's: all three
        questionnaire.offer(a, {'on': 'event:8/0', 'what': 'SS1', 'kind': 'live', 'short': 'SS1'})
        self.assertEqual((a.quiz['full'], a.quiz['tab']), (True, 'question'))
        self.assertIn('1 OF 3', json.dumps(questionnaire.panel(a, self.kit())))

    def test_the_comment_key_records_or_opens_the_box(self):
        """The user, 2 Dec 2026: "for comment or record use also the old key binding (like F9 in my case)": the mod is
        told the key and what it does; RECORD and TYPE say it over the stage."""
        from acr_daily import questionnaire
        import json
        a = bare_app()
        a._on_stage = lambda: True
        a.watch = None
        a.dailies = {}
        a.ingame_keys = lambda: {'drive': 'F8', 'comment': 'F7', 'close': 'F10'}
        questionnaire.offer(a, {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'})
        self.assertEqual(questionnaire.stage_state(a)['key'], 'F7')
        self.assertEqual(questionnaire.stage_state(a)['act'], 'rec')
        with mock.patch.object(questionnaire, 'voice') as v:
            self.assertEqual(questionnaire.hotkey(a), 'rec')
        v.assert_called_once_with(a, 'rec')
        self.assertEqual(a.quiz['tab'], 'voice')
        self.assertIn('RECORD  \\u00b7  F7', json.dumps(questionnaire.stage_panel(a, self.kit())))
        questionnaire.tab(a, 'text')
        self.assertEqual(questionnaire.stage_state(a)['act'], 'type')
        with mock.patch.object(questionnaire, 'voice') as v:
            self.assertEqual(questionnaire.hotkey(a), 'type')
        v.assert_not_called()
        self.assertIn('TYPE  \\u00b7  F7', json.dumps(questionnaire.stage_panel(a, self.kit())))
        questionnaire.later(a)
        self.assertIsNone(questionnaire.hotkey(a))

    def test_never_after_a_time_trial_run(self):
        from acr_daily import ttui
        self.assertFalse(hasattr(ttui.TimeTrialUI, '_offer_tt_comment'))
        self.assertNotIn('tt', commentui.NOTE)

    def test_a_league_stage_and_the_dnf_it_ended_on(self):
        a = bare_app()
        a._league_send_stage = mock.Mock(return_value=(200000, 5000))
        a._notify, a._render_leagues = mock.Mock(), mock.Mock()
        ev = {'id': 7, 'name': 'Final', 'kind': 'cup', 'stages': [{'name': 'Sweet Lamb'}]}
        run = {'ev': ev, 'no': 0, 'wait': {'result': {}}}
        a._league_stage_done(run, {'time': 200.0, 'penalty': 5.0})
        self.assertEqual(a.comment_offer, {'on': 'event:7/0', 'what': 'Final · SS1 · 3:25.000', 'kind': 'cup', 'short': 'SS1'})
        a._league_dnf_entry = mock.Mock()
        ev2 = {'id': 8, 'name': 'Round 2', 'stages': [{}, {}], 'entry': {'status': 'running', 'done': 1}}
        a._league_failed({'ev': ev2, 'no': 1}, 'retired')
        self.assertEqual(a.comment_offer, {'on': 'event:8/1', 'what': 'Round 2 · SS2 · DNF', 'kind': 'league', 'short': 'SS2'})


class Sending(unittest.TestCase):
    def go(self, a, offer, text):
        box = mock.Mock()
        with mock.patch('acr_daily.commentui.threading.Thread', **SYNC):
            a._send_comment(offer, text, box)
        run_ui(a)
        return box

    def test_sent_then_said(self):
        a = bare_app()
        o = {'on': DAY + '/1', 'what': 'SS1 · Peïra Cava · 3:21.456', 'kind': 'daily', 'short': 'SS1'}
        box = self.go(a, o, 'Clean run')
        a.api.comment.assert_called_once_with(DAY + '/1', 'Clean run')
        box.sent.assert_called_once_with('Clean run')
        self.assertEqual(a._comment_said, {DAY + '/1': 'Clean run'})
        self.assertIn('Comment sent: SS1 · Peïra Cava · 3:21.456', a.sub_l.configure.call_args.kwargs['text'])
        a.refresh_board.assert_called_once()
        self.go(a, o, '')
        self.assertEqual(a.sub_l.configure.call_args.kwargs['text'], 'Comment taken back.')

    def test_a_league_stage_after_its_result(self):
        a = bare_app()
        order = mock.Mock()
        a.flush_leagues, a.api.comment = order.flush, order.comment
        self.go(a, {'on': 'event:7/0', 'what': 'Final · SS1', 'kind': 'cup', 'short': 'SS1'}, 'GG')
        self.assertEqual([c[0] for c in order.mock_calls], ['flush', 'comment'])

    def test_refused_said_in_the_box(self):
        a = bare_app()
        a.api.comment.side_effect = api_mod.ApiError('too late to comment on that daily', 409)
        box = self.go(a, {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'}, 'x')
        box.failed.assert_called_once_with('too late to comment on that daily')
        box.sent.assert_not_called()

    def test_no_window_any_more(self):
        """The user, 1 Dec 2026: "remove the window where people write comments": the questionnaire instead."""
        a = bare_app()
        a.comment_offer = {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'}
        with mock.patch('acr_daily.commentui.CommentCard') as card:
            self.assertIsNone(a.open_comment())
        card.assert_not_called()
        self.assertEqual(a.quiz['on'], DAY + '/1')

    def test_signed_out_no_card(self):
        a = bare_app()
        a.s['token'] = ''
        a.comment_offer = {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'}
        with mock.patch('acr_daily.commentui.CommentCard') as card:
            self.assertIsNone(a.open_comment())
        card.assert_not_called()


class NextDaily(unittest.TestCase):
    """After a daily's run (app._offer_next): one card, once its time is on the server: the comment and DRIVE on the
    other daily; without a comment to offer, the other daily's DRIVE alone."""

    def app(self):
        a = bare_app()
        a.dailies[2] = {'ch': {'id': DAY + '/2', 'slot': 2, 'stageName': 'Sweet Lamb', 'car': 'C'}, 'board': {'entries': []}}
        a.awaiting, a._driven, a.drive_click = [], lambda slot: False, mock.Mock()
        a.open_comment = mock.Mock(return_value=True)
        a._next_pending.add(1)
        return a

    def test_the_comment_with_drive_on_the_other_daily(self):
        a = self.app()
        a.comment_offer = {'on': DAY + '/1', 'what': 'SS1 · Peïra Cava · 3:21.456', 'kind': 'daily', 'short': 'SS1'}
        a._offer_next(1, 2, 'finished')
        kw = a.open_comment.call_args.kwargs
        self.assertEqual((kw['title'], kw['drive'][0]), ('SS1 FINISHED', 'DRIVE SS2 ›  restarts the game'))
        kw['drive'][1]()
        a.drive_click.assert_called_once_with(2, confirm=False)
        self.assertEqual(a._next_pending, set())

    def test_the_other_one_driven_meanwhile_the_comment_alone(self):
        a = self.app()
        a._driven = lambda slot: slot == 2
        a.comment_offer = {'on': DAY + '/1', 'what': 'SS1', 'kind': 'daily', 'short': 'SS1'}
        a._offer_next(1, 2, 'dnf')
        self.assertEqual((a.open_comment.call_args.kwargs['title'], a.open_comment.call_args.kwargs['drive']), ('SS1 DNF', None))

    def test_no_comment_in_after_a_while_drive_alone(self):
        from acr_daily import app as app_mod
        a = self.app()
        with mock.patch('acr_daily.app.time.monotonic', side_effect=[100.0, 100.0 + app_mod.COMMENT_WAIT_S + 1]), \
                mock.patch('acr_daily.app.nextcard.NextCard') as card:
            a._offer_next(1, 2, 'finished')
            card.assert_not_called()                             # (waiting for the server's answer)
            run_ui(a)
        a.open_comment.assert_not_called()
        self.assertEqual(card.call_args.args[5], 'DRIVE SS2 ›  restarts the game')


class Card(unittest.TestCase):
    """The card itself, on a real Tk (skipped without a display)."""

    def setUp(self):
        self.root = tk_root()
        self.addCleanup(self.root.destroy)

    def card(self, sent=None, drive=None, text=''):
        return commentui.CommentCard(self.root, (10, 10), 'SS1 FINISHED', 'SS1 · Peïra Cava · 3:21.456',
                                     commentui.NOTE['daily'], text, (sent if sent is not None else []).append, drive=drive)

    def test_one_line_cut_to_max_sent_without_extra_spaces(self):
        sent = []
        d = self.card(sent)
        d.var.set('  Lost   the rear  ')
        d._send()
        self.assertEqual(sent, ['Lost the rear'])
        self.assertTrue(d.busy)
        d.failed('too late')
        self.assertFalse(d.busy)
        self.assertEqual(d.msg.cget('text'), 'Not sent: too late')
        d.var.set('y' * (MAX + 30))                       # (a long paste)
        self.assertEqual(len(d.var.get()), MAX)
        self.assertEqual(d.count.cget('text'), '%d / %d' % (MAX, MAX))
        d.close()
        self.assertFalse(d.alive)

    def test_it_closes_by_itself_unless_its_box_is_used(self):
        d = self.card()
        self.assertEqual(d.bar.winfo_manager(), 'pack')
        d.left = 0.05
        d._tick()
        self.assertFalse(d.alive)                         # (untouched: gone)
        d = self.card()
        d.entry.event_generate('<Key>', keysym='a')       # (a key in the box: it stays)
        d.var.set('Lost the rear')
        self.assertTrue(d.writing)
        self.assertEqual(d.bar.winfo_manager(), '')
        d.left = 0.05
        for _i in range(5):
            d._tick()
        self.assertTrue(d.alive)
        d.close()
        d = self.card()
        d._grab()                                         # (a click in it: the same)
        self.assertTrue(d.writing)
        d.close()

    def test_sent_it_closes_or_stays_for_drive(self):
        d = self.card()
        d.sent('GG')
        self.assertFalse(d.alive)
        went = []
        d = self.card(drive=('DRIVE SS2 ›  restarts the game', lambda: went.append(2)))
        self.assertEqual(d.drive_b.cget('text'), 'DRIVE SS2 ›  restarts the game')
        d.var.set('GG')
        d.sent('GG')
        self.assertTrue(d.alive)
        self.assertEqual((d.msg.cget('text'), d.writing, d.bar.winfo_manager()), ('✓ Comment sent.', False, 'pack'))
        d.win.update()                                    # (on screen first: Windows drops a click on a window that isn't)
        d.drive_b.event_generate('<Button-1>')
        self.assertEqual(went, [2])
        self.assertFalse(d.alive)

    def test_what_was_sent_before_fills_it_unless_typed_meanwhile(self):
        d = self.card()
        d.prefill('From the server')
        self.assertEqual(d.var.get(), 'From the server')
        self.assertFalse(d.writing)                       # (filled in: the bar still runs)
        d2 = self.card()
        d2.var.set('typing')
        d2.prefill('From the server')
        self.assertEqual(d2.var.get(), 'typing')
        d.close()
        d2.close()

    def test_the_next_card_drive_and_not_now(self):
        c = nextcard.NextCard(self.root, (10, 10), 'SS1 FINISHED', 'Next: SS2', 'C', 'DRIVE', lambda: None)
        self.assertFalse(hasattr(c, 'comment_b'))
        c.close()

    def test_the_commit_cards_rules_one_under_another(self):
        """The commit card's numbered rules (app.COMMIT_RULES, in any language): each its number, its text indented."""
        from acr_daily import app as app_mod
        steps = nextcard.numbered(app_mod.COMMIT_RULES)
        self.assertEqual([n for n, _t in steps], ['1.', '2.', '3.', '4.'])
        self.assertTrue(steps[0][1].startswith('Press START OFFICIAL RALLY'))
        self.assertIsNone(nextcard.numbered('Just a note.\nNo numbers.'))
        c = nextcard.NextCard(self.root, (10, 10), 'OFFICIAL RALLY · SS1', 'Hafren', 'C', 'START', lambda: None,
                              note=app_mod.COMMIT_RULES, loud=True, close_s=None, banner=app_mod.COMMIT_BANNER)
        import tkinter as tk

        def texts(w):
            return ([w.cget('text')] if isinstance(w, tk.Label) else []) + [t for x in w.winfo_children() for t in texts(x)]
        said = texts(c.win)
        self.assertNotIn(app_mod.COMMIT_RULES, said)                        # (no wall of text)
        self.assertIn(steps[3][1], said)
        self.assertIn('4.', said)
        c.close()


if __name__ == '__main__':
    unittest.main()


class OpenToEveryone(unittest.TestCase):
    """Comments other drivers can read (#119): a league stage's line, FOR EVERYONE once the event has closed, when its
    organizer left it to each driver (commentsMode 'driver'); not on a daily's, nor when the organizer chose."""

    def kit(self):
        from acr_daily import ingamekit as k
        return {'box': k.box, 'col': k.col, 'row': k.row, 'sp': k.sp, 'size': k.size, 'txt': k.txt, 'edit': k.edit,
                'primary': k.primary, 'quiet': k.quiet, 'btn': k.btn,
                'c': {n: 'FFFFFF' for n in ('WHITE', 'SOFT', 'PANEL', 'PANEL2', 'LINE2', 'ACC', 'BG', 'BAD')}}

    def test_the_drivers_choice(self):
        import json
        from acr_daily import questionnaire
        a = bare_app()
        a.api.comment = mock.Mock(return_value={'comment': {}})
        a.flush_leagues = mock.Mock()
        a.offer_comment('event:12/0', 'Round 1 · SS1 · 4:10.705', 'league', 'SS1', mode='driver')
        while a.quiz['tab'] != 'text':
            questionnaire.next_step(a) if a.quiz['tab'] != 'question' else (questionnaire.pick(a, 0), questionnaire.next_step(a))
        self.assertIn('quiz:open', json.dumps(questionnaire.panel(a, self.kit())))
        questionnaire.text(a, 'Puncture at the split')
        questionnaire.toggle_open(a)
        with mock.patch('acr_daily.questionnaire.threading.Thread', **SYNC):
            questionnaire.send(a, lambda fn, *x: fn(*x))
        self.assertEqual(a.api.comment.call_args.kwargs, {'open_': True})
        self.assertEqual(a.api.comment.call_args.args[:2], ('event:12/0', 'Puncture at the split'))

    def test_not_when_the_organizer_chose_nor_on_a_daily(self):
        import json
        from acr_daily import questionnaire
        for on, kind, mode in (('event:12/0', 'league', 'open'), ('event:12/0', 'league', 'private'), (DAY + '/1', 'daily', None)):
            a = bare_app()
            a.offer_comment(on, 'SS1', kind, 'SS1', mode=mode)
            a.quiz['tab'] = 'text'
            self.assertNotIn('quiz:open', json.dumps(questionnaire.panel(a, self.kit())), (on, mode))
            questionnaire.toggle_open(a)
            self.assertIsNone(a.quiz['open'])

    def test_the_api_sends_it(self):
        a = api_mod.Api.__new__(api_mod.Api)
        with mock.patch.object(api_mod.Api, '_req', return_value={}) as req:
            a.comment('event:3/0', None, open_=False)
            req.assert_called_with('POST', '/api/comments', {'on': 'event:3/0', 'open': False}, auth=True)
            a.comment(DAY + '/1', 'x', open_=True)
            req.assert_called_with('POST', '/api/comments', {'on': DAY + '/1', 'text': 'x'}, auth=True)
