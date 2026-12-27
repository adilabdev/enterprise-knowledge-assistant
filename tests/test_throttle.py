from app.auth.throttle import LoginThrottle


class FakeClock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


def make(max_failures=3, window=60):
    clock = FakeClock()
    return LoginThrottle(max_failures=max_failures, window_seconds=window, clock=clock), clock


def test_not_blocked_initially():
    throttle, _ = make()
    assert not throttle.is_blocked(("ip", "ali"))


def test_blocked_after_max_failures():
    throttle, _ = make()
    for _ in range(2):
        throttle.record_failure(("ip", "ali"))
    assert not throttle.is_blocked(("ip", "ali"))
    throttle.record_failure(("ip", "ali"))
    assert throttle.is_blocked(("ip", "ali"))


def test_block_expires_after_the_window():
    throttle, clock = make()
    for _ in range(3):
        throttle.record_failure(("ip", "ali"))
    clock.now += 61
    assert not throttle.is_blocked(("ip", "ali"))


def test_reset_clears_failures():
    throttle, _ = make()
    for _ in range(3):
        throttle.record_failure(("ip", "ali"))
    throttle.reset(("ip", "ali"))
    assert not throttle.is_blocked(("ip", "ali"))


def test_keys_are_independent():
    throttle, _ = make()
    for _ in range(3):
        throttle.record_failure(("ip-1", "ali"))
    assert throttle.is_blocked(("ip-1", "ali"))
    assert not throttle.is_blocked(("ip-2", "ali"))
    assert not throttle.is_blocked(("ip-1", "ayse"))


def test_retry_after_counts_down_to_the_oldest_failure_leaving():
    throttle, clock = make(max_failures=3, window=60)
    for _ in range(3):
        throttle.record_failure(("ip", "ali"))
    assert throttle.retry_after(("ip", "ali")) == 60
    clock.now += 45
    assert throttle.retry_after(("ip", "ali")) == 15