"""The story's sound (story.py): one piece of music, faded over into the next, any number of effects over it, and one
voice. MP3s through Windows' own MCI (winmm), as WATCH's commentary (commentator.Player), in a thread of its own: the
app never waits for a file to open. Effects a stage is going to need are opened before (ready()), so a scare's sound is
there with it, not a tenth of a second after.

Files: story/sound/<name>.mp3 (their makers and licences: story/CREDITS.txt), story/voice/<line id>.mp3 once the
lines are recorded (docs/story-mode.md). A file that isn't there: silence, never an error.
"""
import ctypes
import os
import queue
import threading
import time

DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'story')
SOUND_DIR = os.path.join(DIR, 'sound')
VOICE_DIR = os.path.join(DIR, 'voice')
FADE_S = 1.4
DUCK = 0.45                        # the music under a voice


def sound_path(name):
    p = os.path.join(SOUND_DIR, '%s.mp3' % name)
    return p if os.path.exists(p) else None


def voice_path(line):
    p = os.path.join(VOICE_DIR, '%s.mp3' % line)
    return p if os.path.exists(p) else None


def _winmm(cmd, want=False):
    try:
        winmm = ctypes.windll.winmm
    except (AttributeError, OSError):
        return None
    buf = ctypes.create_unicode_buffer(128)
    if winmm.mciSendStringW(cmd, buf, 127, 0):
        return None
    return buf.value if want else ''


_lengths = {}


def length_s(path, mci=_winmm):
    """How long an MP3 plays, s, or None (looked up once a file)."""
    if not path:
        return None
    if path not in _lengths:
        got = None
        if mci('open "%s" type mpegvideo alias acrstorylen' % path) is not None:
            mci('set acrstorylen time format milliseconds')
            ms = mci('status acrstorylen length', want=True)
            got = int(ms) / 1000.0 if ms and ms.isdigit() else None
            mci('close acrstorylen')
        _lengths[path] = got
    return _lengths[path]


class Sound:
    """music(name), sfx(name), voice(line id), hold(True) while the story isn't on the screen, stop()."""

    def __init__(self, mci=_winmm, clock=time.monotonic, threaded=True):
        self._mci, self.now, self.threaded = mci, clock, threaded
        self.q = queue.Queue()
        self.volumes = {'music': 70, 'sfx': 85, 'voice': 100}
        self._thread = None
        self._n = 0
        self._music = None              # {'alias', 'name', 'vol', 'to'}
        self._old = []                  # the ones fading out
        self._sfx = {}                  # alias -> its volume
        self._ready = {}                # name -> an alias opened and waiting
        self._voice = None
        self._held = False
        self._last = None

    # ---- asked for (any thread)
    def _ask(self, *cmd):
        self.q.put(cmd)
        if self.threaded and self._thread is None:
            self._thread = threading.Thread(target=self._loop, daemon=True, name='story sound')
            self._thread.start()

    def music(self, name):
        self._ask('music', None if name in (None, '', 'none') else name)

    def sfx(self, name, k=1.0):
        self._ask('sfx', name, k)

    def ready(self, names):
        self._ask('ready', tuple(names))

    def voice(self, line):
        self._ask('voice', line)

    def hush_voice(self):
        self._ask('voice', None)

    def hold(self, on):
        if on != self._held:
            self._held = on
            self._ask('hold', on)

    def set_volumes(self, music=None, sfx=None, voice=None):
        for k, v in (('music', music), ('sfx', sfx), ('voice', voice)):
            if v is not None:
                self.volumes[k] = max(0, min(100, int(v)))
        self._ask('volumes')

    def stop(self):
        self._ask('stop')

    # ---- done (the thread, or step() in the tests)
    def _loop(self):
        while True:
            try:
                cmd = self.q.get(timeout=0.05)
            except queue.Empty:
                cmd = None
            try:
                self.step(cmd)
            except Exception:                      # (a sound is never worth the story)
                pass

    def _open(self, path):
        self._n += 1
        alias = 'acrstory%d' % self._n
        return alias if self._mci('open "%s" type mpegvideo alias %s' % (path, alias)) is not None else None

    def _vol(self, alias, v):
        self._mci('setaudio %s volume to %d' % (alias, max(0, min(1000, int(v)))))

    def step(self, cmd=None):
        now = self.now()
        dt = 0.05 if self._last is None else max(0.0, min(0.5, now - self._last))
        self._last = now
        if cmd is not None:
            getattr(self, '_do_' + cmd[0])(*cmd[1:])
        if self._held:
            return
        # the music towards where it should be; the ones going, gone at nothing
        if self._music is not None:
            m = self._music
            want = self.volumes['music'] * 10.0 * (DUCK if self._voice else 1.0)
            if abs(m['vol'] - want) > 1:
                d = 1000.0 * dt / FADE_S
                m['vol'] = min(want, m['vol'] + d) if m['vol'] < want else max(want, m['vol'] - d)
                self._vol(m['alias'], m['vol'])
        for m in list(self._old):
            m['vol'] -= 1000.0 * dt / FADE_S
            if m['vol'] <= 0:
                self._mci('close %s' % m['alias'])
                self._old.remove(m)
            else:
                self._vol(m['alias'], m['vol'])
        for alias in list(self._sfx):
            if now - self._sfx[alias] > 0.4 and self._mci('status %s mode' % alias, want=True) != 'playing':
                self._mci('close %s' % alias)
                del self._sfx[alias]
        if self._voice and now - self._voice[1] > 0.4 and self._mci('status %s mode' % self._voice[0], want=True) != 'playing':
            self._mci('close %s' % self._voice[0])
            self._voice = None

    def _do_music(self, name):
        if (self._music or {}).get('name') == name:
            return
        if self._music is not None:
            self._old.append(self._music)
            self._music = None
        path = sound_path(name) if name else None
        alias = self._open(path) if path else None
        if alias:
            self._vol(alias, 0)
            if self._mci('play %s repeat' % alias) is None:
                self._mci('close %s' % alias)
                return
            if self._held:
                self._mci('pause %s' % alias)
            self._music = {'alias': alias, 'name': name, 'vol': 0.0}

    def _do_ready(self, names):
        for name in list(self._ready):
            if name not in names:
                self._mci('close %s' % self._ready.pop(name))
        for name in names:
            path = sound_path(name) if name not in self._ready else None
            alias = self._open(path) if path else None
            if alias:
                self._mci('cue %s output' % alias)      # (its first sound decoded and waiting)
                self._ready[name] = alias

    def _do_sfx(self, name, k):
        if self._held:
            return
        alias = self._ready.pop(name, None)
        if alias is None:
            path = sound_path(name)
            alias = self._open(path) if path else None
        if alias:
            self._vol(alias, self.volumes['sfx'] * 10.0 * k)
            if self._mci('play %s' % alias) is None:
                self._mci('close %s' % alias)
            else:
                self._sfx[alias] = self.now()

    def _do_voice(self, line):
        if self._voice:
            self._mci('close %s' % self._voice[0])
            self._voice = None
        path = voice_path(line) if line and not self._held else None
        alias = self._open(path) if path else None
        if alias:
            self._vol(alias, self.volumes['voice'] * 10.0)
            if self._mci('play %s' % alias) is None:
                self._mci('close %s' % alias)
            else:
                self._voice = (alias, self.now())

    def _do_hold(self, on):
        word = 'pause' if on else 'resume'
        for alias in [m['alias'] for m in [self._music] + self._old if m] + list(self._sfx) + ([self._voice[0]] if self._voice else []):
            self._mci('%s %s' % (word, alias))

    def _do_volumes(self):
        for alias in self._sfx:
            self._vol(alias, self.volumes['sfx'] * 10.0)
        if self._voice:
            self._vol(self._voice[0], self.volumes['voice'] * 10.0)

    def _do_stop(self):
        for alias in [m['alias'] for m in [self._music] + self._old if m] + list(self._sfx) + list(self._ready.values()) + \
                ([self._voice[0]] if self._voice else []):
            self._mci('close %s' % alias)
        self._music, self._old, self._sfx, self._ready, self._voice, self._held = None, [], {}, {}, None, False
