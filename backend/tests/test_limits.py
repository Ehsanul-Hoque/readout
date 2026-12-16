from app.limits import SlidingWindow


class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def test_allows_up_to_the_limit_then_says_how_long_to_wait() -> None:
    clock = Clock()
    limiter = SlidingWindow(limit=2, window=60, clock=clock)

    assert limiter.take("a") is None
    clock.now += 10
    assert limiter.take("a") is None
    clock.now += 5
    assert limiter.take("a") == 45  # the first request leaves the window at 1060


def test_requests_leave_the_window_as_it_slides() -> None:
    clock = Clock()
    limiter = SlidingWindow(limit=1, window=60, clock=clock)
    limiter.take("a")

    clock.now += 59.9
    assert limiter.take("a") is not None
    clock.now += 0.1
    assert limiter.take("a") is None


def test_refused_requests_do_not_use_up_the_budget() -> None:
    clock = Clock()
    limiter = SlidingWindow(limit=1, window=60, clock=clock)
    limiter.take("a")
    for _ in range(5):
        clock.now += 10
        limiter.take("a")  # refused, so not counted

    clock.now += 10  # 60 s after the one counted request; the refused ones are more recent
    assert limiter.take("a") is None


def test_each_name_has_its_own_budget() -> None:
    limiter = SlidingWindow(limit=1, window=60, clock=Clock())

    assert limiter.take("a") is None
    assert limiter.take("b") is None
    assert limiter.take("a") is not None


def test_idle_names_are_forgotten_once_there_are_many(monkeypatch) -> None:
    # Memory is the only observable here, so this one looks inside the limiter.
    monkeypatch.setattr("app.limits._SWEEP_ABOVE", 2)
    clock = Clock()
    limiter = SlidingWindow(limit=1, window=60, clock=clock)
    limiter.take("a")
    limiter.take("b")

    clock.now += 60
    limiter.take("c")
    limiter.take("d")

    assert set(limiter._times) == {"c", "d"}


def test_many_names_are_swept_at_most_once_per_window(monkeypatch) -> None:
    # Above the threshold, sweeping on every request would scan the whole map each time
    # (made-up keys cost nothing), so the sweep runs at most once per window.
    monkeypatch.setattr("app.limits._SWEEP_ABOVE", 2)
    clock = Clock()
    limiter = SlidingWindow(limit=1, window=60, clock=clock)
    sweeps = []
    real_sweep = limiter._sweep
    monkeypatch.setattr(limiter, "_sweep", lambda now: (sweeps.append(now), real_sweep(now)))

    for n in range(100):
        limiter.take(f"name-{n}")
    clock.now += 59
    limiter.take("one more")
    clock.now += 1
    limiter.take("and another")

    assert sweeps == [1000.0, 1060.0]
