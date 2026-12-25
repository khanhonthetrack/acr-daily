"""ACR-Daily.exe --rebuild-lists: the one stage list and the one car list (stagelist.py, carlist.py) made right for the
mods in the game now, with no window, and the program ends. For ACR Launcher (github.com/VictorLab75/
AssettoCorsaRally-Launcher), which runs it before it starts the game: a stage put in or taken out there while ACR Daily is
closed left our list out of date until the app's next start (its developer, 25 Dec 2026).

The program's exit code says how it went:
  0  DONE       the lists are right for the mods there now (made again, or nothing to do: under a second)
  1  FAILED     they couldn't be made, and no old one is left in the game (why: logs\\stagelist.log)
  2  GAME_OPEN  the game is running: nothing done
  3  APP_BUSY   ACR Daily is open and busy (a stage being made or put in), or didn't answer: nothing known
  4  NO_GAME    the game wasn't found

With ACR Daily open, the open one makes them (two at once would work in one folder): asked through REQUEST in the app's
folder, which it looks for every second (Listener), its answer in ANSWER. Where the program is, and that it knows this
option, is in APP (%APPDATA%\\ACR Daily\\app.json), written at each start: an older one would just open its window."""
import json
import os
import sys
import time
import uuid

from . import __version__, settings

FLAG = '--rebuild-lists'
DONE, FAILED, GAME_OPEN, APP_BUSY, NO_GAME = 0, 1, 2, 3, 4
REQUEST, ANSWER, BUSY, APP = 'rebuild-lists.request', 'rebuild-lists.answer', 'rebuild-lists.busy', 'app.json'
HEARD_S = 20.0                       # the open app takes the request within this, or it isn't going to
ANSWER_S = 600.0
START_WAIT_S = 300.0                 # the app started while the lists are being made waits for them this long


def _path(name):
    return os.path.join(settings.DIR, name)


def _write(name, data):
    os.makedirs(settings.DIR, exist_ok=True)
    tmp = _path(name) + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(data, f)
    os.replace(tmp, _path(name))


def _read(name):
    try:
        with open(_path(name), encoding='utf-8') as f:
            got = json.load(f)
        return got if isinstance(got, dict) else None
    except (OSError, ValueError):
        return None


def _drop(name):
    try:
        os.remove(_path(name))
    except OSError:
        pass


def log(text):
    """A line in logs\\stagelist.log, as the app's own."""
    try:
        os.makedirs(_path('logs'), exist_ok=True)
        with open(os.path.join(_path('logs'), 'stagelist.log'), 'a', encoding='utf-8') as f:
            f.write('%s rebuild: %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), text))
    except OSError:
        pass


def say_where():
    """APP written: this program's file, its version, and the option it takes. Only the built program (from source there
    is no one file to start)."""
    if not getattr(sys, 'frozen', False):
        return
    here = {'exe': sys.executable, 'version': __version__, 'rebuildLists': FLAG}
    try:
        if _read(APP) != here:
            _write(APP, here)
    except OSError:
        pass


def right(game):
    """The lists in the game (and ACR Remixer's menu tables over them) are the ones for the mods there now, none where one is wanted being wrong too (a build of the
    game they can't be made for)."""
    from . import carlist, remix, stagelist
    return not remix.tables_wrong(game) and stagelist.wanted(game) == stagelist.present(game) and not stagelist.stale(game) and \
        carlist.wanted(game) == carlist.present(game) and not carlist.stale(game)


def run(game):
    """The lists made right, here and now. -> an exit code."""
    from . import carlist, community, remix, school, stageexport, stagelist
    if not game:
        return NO_GAME
    if community.game_running():
        return GAME_OPEN
    tool = settings.load().get(stageexport.SETTING)
    tool = tool if tool and stageexport.is_tool(tool) else None
    school.put_back(game)                                # (an install cut short: the other sets' tables back)
    community.drop_orphan_registries(game)
    if carlist.due(game):
        try:
            carlist.build(game, tool)
        except stagelist.ListError as e:
            log('cars: %s' % e)
    tables, made = remix.tables_due(game) or remix.tables_behind(game), False
    for _pass in range(3):                               # (a mod changed as the list was made: once more)
        need, have = stagelist.needed(game), stagelist.present(game)
        if need == have and not stagelist.stale(game):
            break
        tables = True                                    # (ACR Remixer's menu tables hold a copy of its rows)
        try:
            stagelist.build(game, tool)
            made = stagelist.present(game)
        except stagelist.ListError as e:
            log('stages: %s' % e)
            break
    if tables and not community.game_running():
        ours = made and not stagelist.stale(game)
        if remix.refresh_tables(game, force=True) and ours:
            stagelist.resign(game)
    if remix.tables_wrong(game):
        log("ACR Remixer's menu tables couldn't be made again for the remixed stages there now")
    if community.game_running() and not right(game):
        return GAME_OPEN
    return DONE if right(game) else FAILED


def ask(sleep=time.sleep, clock=time.monotonic):
    """The open ACR Daily asked to do it. -> its exit code, or APP_BUSY."""
    me = uuid.uuid4().hex
    _drop(ANSWER)
    _write(REQUEST, {'id': me})
    heard, end = clock() + HEARD_S, clock() + ANSWER_S
    while clock() < end:
        got = _read(ANSWER)
        if got and got.get('id') == me:
            _drop(ANSWER)
            return got['code'] if got.get('code') in (DONE, FAILED, GAME_OPEN, APP_BUSY, NO_GAME) else FAILED
        if clock() >= heard and os.path.exists(_path(REQUEST)):
            break                                        # (an app without this, or one that hangs)
        sleep(0.25)
    _drop(REQUEST)
    return APP_BUSY


def being_made():
    """Another copy is at it (or was, and was killed: the caller only waits while that copy lives, single.acquire)."""
    return os.path.exists(_path(BUSY))


def main():
    from . import single
    try:
        if not single.acquire():
            if being_made():                             # (two of these at once: the first one's lists are this one's too)
                if not single.acquire(wait_s=START_WAIT_S):
                    return APP_BUSY
            else:
                return ask()
        _write(BUSY, {'pid': os.getpid()})
        try:
            say_where()
            from .modinstall import game_dir
            return run(game_dir())
        finally:
            _drop(BUSY)
    except Exception as e:                               # (never a window: its caller waits for the code)
        log('%s: %s' % (type(e).__name__, e))
        return FAILED


class Listener:
    """In the open app: REQUEST looked for every second, the lists made as after an install, the answer written."""
    EVERY_MS = 1000

    def __init__(self, app):
        self.app, self.id, self.started = app, None, False
        _drop(REQUEST)                                   # (one nobody waits for any more)
        app.root.after(self.EVERY_MS, self.tick)

    def tick(self):
        try:
            self.look()
        except Exception as e:                           # (never takes the app down)
            log('%s: %s' % (type(e).__name__, e))
            self.answer(FAILED)
        self.app.root.after(self.EVERY_MS, self.tick)

    def answer(self, code):
        if self.id:
            who, self.id, self.started = self.id, None, False
            try:
                _write(ANSWER, {'id': who, 'code': code})
            except OSError:
                pass

    def look(self):
        a = self.app
        if self.id is None:
            if not os.path.exists(_path(REQUEST)):
                return
            self.id = (_read(REQUEST) or {}).get('id')
            _drop(REQUEST)
            if self.id is None:
                return
        if getattr(a, '_lists_busy', False) or getattr(a, '_lists_tools_busy', False):
            return                                       # (at it: looked at again in a second)
        from . import community
        if not a._community_game:
            a._community_game = community._game()
        game = a._community_game
        if not game:
            return self.answer(NO_GAME)
        if right(game):
            return self.answer(DONE)
        if community.game_running():
            return self.answer(GAME_OPEN)
        if a._export_ahead() is not None or getattr(a, '_all_queue', None) is not None:
            return self.answer(APP_BUSY)
        if self.started:
            return self.answer(FAILED)
        self.started = True
        a._lists_update(force=True)
