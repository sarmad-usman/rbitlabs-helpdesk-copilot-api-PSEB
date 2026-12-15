"""Timeout and retry helpers for calling an unreliable provider.

This module has no web or database dependencies, so it can be unit tested on
its own. The rules are:

* Every attempt runs under a hard timeout (the caller stops waiting).
* Only *transient* failures are retried: ProviderTimeout and ProviderUnavailable.
* Retries use exponential backoff with a little jitter, capped at a maximum.
* When all attempts fail, the LAST error is raised so the API can map it to
  504 (timed out) or 503 (unavailable). Internal details are never exposed.
"""
from __future__ import annotations

import logging
import random
import time
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeout
from dataclasses import dataclass
from typing import Callable, TypeVar

logger = logging.getLogger("orbit.provider")

T = TypeVar("T")


class ProviderError(Exception):
    """Base class for provider failures that are safe to describe to clients."""


class ProviderTimeout(ProviderError):
    """The provider did not answer within the time limit (transient)."""


class ProviderUnavailable(ProviderError):
    """The provider failed in a way that may succeed on retry (transient)."""


class ProviderRejected(ProviderError):
    """The provider refused the request. Retrying would not help (permanent)."""


RETRYABLE = (ProviderTimeout, ProviderUnavailable)

# Python threads cannot be killed, so a timed-out attempt keeps running in the
# background until it ends. The pool is bounded so a slow provider cannot create
# unlimited threads; threads are only started when needed.
MAX_PROVIDER_THREADS = 32
_executor = ThreadPoolExecutor(max_workers=MAX_PROVIDER_THREADS, thread_name_prefix="provider")


@dataclass(frozen=True)
class RetryPolicy:
    timeout_seconds: float = 2.0
    max_retries: int = 2
    backoff_base_seconds: float = 0.2
    backoff_max_seconds: float = 2.0

    @property
    def max_attempts(self) -> int:
        return self.max_retries + 1

    def delay_before_retry(self, retry_number: int, jitter: Callable[[], float] = random.random) -> float:
        """Delay before retry 1, 2, 3...: base * 2**(n-1), capped, plus up to 10% jitter."""
        raw = min(self.backoff_base_seconds * (2 ** (retry_number - 1)), self.backoff_max_seconds)
        return raw + raw * 0.1 * jitter()


def call_with_timeout(fn: Callable[[], T], timeout_seconds: float) -> T:
    """Run ``fn`` and stop waiting after ``timeout_seconds``.

    Exceptions raised by ``fn`` propagate unchanged. If time runs out we raise
    ProviderTimeout. A real network provider should ALSO set its own client
    timeout (for example httpx.Timeout) so the underlying socket is closed.
    """
    future = _executor.submit(fn)
    try:
        return future.result(timeout=timeout_seconds)
    except (FutureTimeout, TimeoutError):  # builtin TimeoutError covers socket-style timeouts raised by fn itself
        future.cancel()  # only helps if it has not started yet
        raise ProviderTimeout(f"Provider did not respond within {timeout_seconds:g}s") from None


def call_with_retries(
    fn: Callable[[], T],
    policy: RetryPolicy,
    *,
    sleep: Callable[[float], None] = time.sleep,
    jitter: Callable[[], float] = random.random,
) -> T:
    """Call ``fn`` under the timeout, retrying transient failures with backoff."""
    last_error: ProviderError | None = None
    for attempt in range(1, policy.max_attempts + 1):
        started = time.monotonic()
        try:
            result = call_with_timeout(fn, policy.timeout_seconds)
            if attempt > 1:
                logger.info("provider recovered on attempt %d/%d", attempt, policy.max_attempts)
            return result
        except RETRYABLE as exc:
            last_error = exc
            logger.warning(
                "provider attempt %d/%d failed after %.2fs: %s (%s)",
                attempt, policy.max_attempts, time.monotonic() - started, type(exc).__name__, exc,
            )
            if attempt < policy.max_attempts:
                sleep(policy.delay_before_retry(attempt, jitter))
        except ProviderError:
            # Permanent provider error (e.g. ProviderRejected): do not retry.
            logger.warning("provider attempt %d failed permanently", attempt)
            raise
        except Exception as exc:  # unexpected bug in the provider: hide details, do not loop on it
            logger.exception("provider crashed with an unexpected error")
            raise ProviderUnavailable("Knowledge provider failed unexpectedly") from exc
    assert last_error is not None
    logger.error("provider failed after %d attempts", policy.max_attempts)
    raise last_error
