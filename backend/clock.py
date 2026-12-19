"""Source of wall clock time, so tests can control it."""

import time


class Clock:
    def now(self) -> float:
        """Seconds since the epoch."""
        return time.time()
