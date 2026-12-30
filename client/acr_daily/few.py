"""Jobs done by a few threads at a time: thirty pictures, or the forty runs the boards ask for as the app starts, each on a thread of its
own kept the window waiting for its turn (30 Dec 2026)."""
import collections
import threading


class Few:
    def __init__(self, n):
        self.n, self._running, self._jobs, self._lock = n, 0, collections.deque(), threading.Lock()

    def put(self, job):
        """job() in one of them, after the ones before it. The threads end when nothing is left."""
        with self._lock:
            self._jobs.append(job)
            if self._running >= self.n:
                return
            self._running += 1
        threading.Thread(target=self._go, daemon=True).start()

    def _go(self):
        while True:
            with self._lock:
                if not self._jobs:
                    self._running -= 1
                    return
                job = self._jobs.popleft()
            try:
                job()
            except Exception:                        # (one job's trouble: the others all the same)
                pass
