"""A small in-memory rate limiter, per process: enough, as the service runs as one instance."""

import math
import time
from collections import deque
from collections.abc import Callable

# Past this many names (client IPs, key hashes), names with no request in the window are dropped,
# so a stream of one-off callers can't grow memory without bound. The sweep scans every name, so
# it runs at most once per window.
_SWEEP_ABOVE = 10_000


class SlidingWindow:
    """At most `limit` requests per name in any `window` seconds."""

    def __init__(
        self, limit: int, window: float = 60.0, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self.limit = limit
        self.window = window
        self.clock = clock
        self._times: dict[str, deque[float]] = {}
        self._last_sweep = -math.inf

    def take(self, name: str) -> float | None:
        """Count a request for `name`: None if it's allowed, else the seconds until it would be.

        A refused request isn't counted, so retrying after the wait always succeeds.
        """
        now = self.clock()
        times = self._times.setdefault(name, deque())
        while times and times[0] <= now - self.window:
            times.popleft()
        if len(times) >= self.limit:
            return times[0] + self.window - now
        times.append(now)
        if len(self._times) > _SWEEP_ABOVE and now - self._last_sweep >= self.window:
            self._sweep(now)
            self._last_sweep = now
        return None

    def _sweep(self, now: float) -> None:
        for name, times in list(self._times.items()):
            if not times or times[-1] <= now - self.window:
                del self._times[name]
