"""Provider timeout + retry behaviour (no web framework needed)."""
import logging
import time

import pytest

from app.reliability import (
    ProviderRejected,
    ProviderTimeout,
    ProviderUnavailable,
    RetryPolicy,
    call_with_retries,
    call_with_timeout,
)


def fast_policy(**overrides) -> RetryPolicy:
    values = dict(timeout_seconds=0.2, max_retries=2, backoff_base_seconds=0.2, backoff_max_seconds=2.0)
    values.update(overrides)
    return RetryPolicy(**values)


class Flaky:
    """Fails with `error` for the first `failures` calls, then returns "ok"."""

    def __init__(self, failures, error=ProviderUnavailable("boom")):
        self.failures, self.error, self.calls = failures, error, 0

    def __call__(self):
        self.calls += 1
        if self.calls <= self.failures:
            raise self.error
        return "ok"


def no_jitter():
    return 0.0


def test_success_on_first_attempt_does_not_sleep():
    sleeps = []
    result = call_with_retries(lambda: "fine", fast_policy(), sleep=sleeps.append)
    assert result == "fine"
    assert sleeps == []


def test_transient_failures_are_retried_until_success():
    provider, sleeps = Flaky(failures=2), []
    assert call_with_retries(provider, fast_policy(), sleep=sleeps.append, jitter=no_jitter) == "ok"
    assert provider.calls == 3
    assert len(sleeps) == 2


def test_gives_up_after_max_attempts_and_raises_last_error():
    provider = Flaky(failures=99)
    with pytest.raises(ProviderUnavailable):
        call_with_retries(provider, fast_policy(max_retries=2), sleep=lambda s: None)
    assert provider.calls == 3  # 1 attempt + 2 retries


def test_zero_retries_means_a_single_attempt():
    provider = Flaky(failures=99)
    with pytest.raises(ProviderUnavailable):
        call_with_retries(provider, fast_policy(max_retries=0), sleep=lambda s: None)
    assert provider.calls == 1


def test_backoff_is_exponential_and_capped():
    policy = fast_policy(backoff_base_seconds=0.2, backoff_max_seconds=0.5)
    delays = [policy.delay_before_retry(n, jitter=no_jitter) for n in (1, 2, 3, 4)]
    assert delays == [0.2, 0.4, 0.5, 0.5]


def test_jitter_adds_at_most_ten_percent():
    policy = fast_policy(backoff_base_seconds=1.0)
    assert policy.delay_before_retry(1, jitter=lambda: 1.0) == pytest.approx(1.1)


def test_sleep_receives_the_backoff_delays():
    sleeps = []
    with pytest.raises(ProviderUnavailable):
        call_with_retries(Flaky(failures=99), fast_policy(max_retries=2, backoff_base_seconds=0.2),
                          sleep=sleeps.append, jitter=no_jitter)
    assert sleeps == [0.2, 0.4]


def test_timeout_really_stops_waiting_for_a_slow_provider():
    started = time.monotonic()
    with pytest.raises(ProviderTimeout):
        call_with_timeout(lambda: time.sleep(1.5), timeout_seconds=0.1)
    assert time.monotonic() - started < 0.8  # returned long before the 1.5s sleep ended


def test_slow_provider_is_retried_and_finally_times_out():
    calls = []

    def slow():
        calls.append(1)
        time.sleep(0.6)

    started = time.monotonic()
    with pytest.raises(ProviderTimeout):
        call_with_retries(slow, fast_policy(timeout_seconds=0.1, max_retries=2), sleep=lambda s: None)
    assert len(calls) == 3
    assert time.monotonic() - started < 1.5


def test_timeout_on_first_attempt_then_success_on_retry():
    calls = []

    def sometimes_slow():
        calls.append(1)
        if len(calls) == 1:
            time.sleep(0.5)
        return "recovered"

    assert call_with_retries(sometimes_slow, fast_policy(timeout_seconds=0.1), sleep=lambda s: None) == "recovered"
    assert len(calls) == 2


def test_builtin_timeout_error_from_provider_counts_as_timeout():
    def socket_like():
        raise TimeoutError("read timed out")

    with pytest.raises(ProviderTimeout):
        call_with_retries(socket_like, fast_policy(max_retries=0), sleep=lambda s: None)


def test_permanent_errors_are_not_retried():
    provider = Flaky(failures=99, error=ProviderRejected("bad request"))
    with pytest.raises(ProviderRejected):
        call_with_retries(provider, fast_policy(), sleep=lambda s: None)
    assert provider.calls == 1


def test_unexpected_bug_is_hidden_and_not_retried():
    provider = Flaky(failures=99, error=ValueError("secret internal detail: /srv/db/password"))
    with pytest.raises(ProviderUnavailable) as info:
        call_with_retries(provider, fast_policy(), sleep=lambda s: None)
    assert provider.calls == 1
    assert "secret internal detail" not in str(info.value)


def test_every_failed_attempt_is_logged(caplog):
    with caplog.at_level(logging.WARNING, logger="orbit.provider"):
        with pytest.raises(ProviderUnavailable):
            call_with_retries(Flaky(failures=99), fast_policy(max_retries=2), sleep=lambda s: None)
    attempts = [r for r in caplog.records if "provider attempt" in r.getMessage()]
    assert len(attempts) == 3
