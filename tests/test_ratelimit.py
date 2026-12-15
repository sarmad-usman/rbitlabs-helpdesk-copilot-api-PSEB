from app.ratelimit import SlidingWindowLimiter


def test_blocks_after_limit_and_reports_retry_after():
    limiter = SlidingWindowLimiter()
    assert limiter.check("ip", limit=2, now=0.0) == (True, 0)
    assert limiter.check("ip", limit=2, now=1.0) == (True, 0)
    allowed, retry_after = limiter.check("ip", limit=2, now=10.0)
    assert allowed is False
    assert retry_after == 50  # oldest request leaves the 60s window at t=60


def test_window_slides():
    limiter = SlidingWindowLimiter()
    limiter.check("ip", limit=1, now=0.0)
    assert limiter.check("ip", limit=1, now=30.0)[0] is False
    assert limiter.check("ip", limit=1, now=60.0)[0] is True


def test_clients_are_counted_separately():
    limiter = SlidingWindowLimiter()
    assert limiter.check("a", limit=1, now=0.0)[0] is True
    assert limiter.check("b", limit=1, now=0.0)[0] is True
    assert limiter.check("a", limit=1, now=1.0)[0] is False


def test_reset_clears_history():
    limiter = SlidingWindowLimiter()
    limiter.check("ip", limit=1, now=0.0)
    limiter.reset()
    assert limiter.check("ip", limit=1, now=1.0)[0] is True
