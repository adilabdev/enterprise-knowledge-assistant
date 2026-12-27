import math
import threading
import time

MAX_KEYS = 10000


class LoginThrottle:
    def __init__(self, max_failures=5, window_seconds=900, clock=time.monotonic):
        self.max_failures = max_failures
        self.window_seconds = window_seconds
        self.clock = clock
        self._failures = {}
        self._lock = threading.Lock()

    def _recent(self, key, now):
        cutoff = now - self.window_seconds
        recent = [stamp for stamp in self._failures.get(key, []) if stamp > cutoff]
        if recent:
            self._failures[key] = recent
        else:
            self._failures.pop(key, None)
        return recent

    def _purge(self, now):
        for key in list(self._failures):
            self._recent(key, now)

    def is_blocked(self, key):
        with self._lock:
            return len(self._recent(key, self.clock())) >= self.max_failures

    def retry_after(self, key):
        with self._lock:
            now = self.clock()
            recent = self._recent(key, now)
            if len(recent) < self.max_failures:
                return 0
            return max(1, math.ceil(recent[0] + self.window_seconds - now))

    def record_failure(self, key):
        with self._lock:
            now = self.clock()
            if len(self._failures) >= MAX_KEYS:
                self._purge(now)
            self._failures.setdefault(key, []).append(now)

    def reset(self, key):
        with self._lock:
            self._failures.pop(key, None)