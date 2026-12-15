"""Knowledge providers and the reliable answer service.

Design notes
------------
* A provider only sees plain data (a list of DocSnippet), never a database
  session. Sessions are not thread safe, and a timed-out provider call may keep
  running in a background thread after the request has finished.
* ``AnswerService`` is the only place that combines the provider with the
  timeout and retry policy from ``app.reliability``.
"""
from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol, Sequence

from sqlmodel import Session, select

from app.config import settings
from app.models import Document
from app.reliability import (
    ProviderError,
    ProviderTimeout,
    ProviderUnavailable,
    RetryPolicy,
    call_with_retries,
)

# Re-exported so routers can import everything provider related from here.
__all__ = [
    "AnswerService", "DocSnippet", "FaultInjectingProvider", "KnowledgeProvider",
    "LocalKnowledgeProvider", "ProviderError", "ProviderTimeout", "ProviderUnavailable",
    "get_answer_service",
]

NO_MATCH_ANSWER = (
    "I could not find supporting information in the uploaded Orbit Labs knowledge documents. "
    "Please upload a relevant document or contact the IT team."
)


@dataclass(frozen=True)
class DocSnippet:
    name: str
    content: str


class KnowledgeProvider(Protocol):
    def search(self, question: str, corpus: Sequence[DocSnippet]) -> tuple[str, list[str]]: ...


class LocalKnowledgeProvider:
    """Small deterministic retrieval adapter for the Orbit Labs demo (no external LLM)."""

    def search(self, question: str, corpus: Sequence[DocSnippet]) -> tuple[str, list[str]]:
        terms = {w.lower().strip(".,?!:;") for w in question.split() if len(w) > 2}
        matches = []
        for doc in corpus:
            text = (doc.content or "").lower()
            score = sum(1 for term in terms if term in text)
            if score:
                matches.append((score, doc))
        matches.sort(key=lambda item: item[0], reverse=True)
        if not matches:
            return NO_MATCH_ANSWER, []
        selected = matches[:3]
        excerpts = [f"[{doc.name}] {doc.content[:700]}" for _, doc in selected]
        return (
            "Based on the available Orbit Labs knowledge documents:\n" + "\n".join(excerpts),
            [doc.name for _, doc in selected],
        )


class FaultInjectingProvider:
    """Demo/testing wrapper that makes a provider misbehave on purpose.

    slow  : every call sleeps longer than the timeout            -> 504 after all retries
    flaky : the first ``fail_times`` calls fail, then it works  -> 200 after retries
    down  : every call fails                                     -> 503 after all retries
    """

    def __init__(self, inner: KnowledgeProvider, mode: str, timeout_seconds: float, fail_times: int = 2):
        self.inner = inner
        self.mode = mode
        self.timeout_seconds = timeout_seconds
        self.fail_times = fail_times
        self.calls = 0

    def search(self, question, corpus):
        self.calls += 1
        if self.mode == "slow":
            time.sleep(self.timeout_seconds + 1.0)
        elif self.mode == "down":
            raise ProviderUnavailable("simulated outage")
        elif self.mode == "flaky" and self.calls <= self.fail_times:
            raise ProviderUnavailable("simulated transient failure")
        return self.inner.search(question, corpus)


class AnswerService:
    def __init__(self, provider: KnowledgeProvider, policy: RetryPolicy):
        self.provider = provider
        self.policy = policy

    def answer(self, question: str, session: Session) -> tuple[str, list[str]]:
        # Read the documents here, in the request thread, then hand plain data to the provider.
        rows = session.exec(select(Document.original_name, Document.content)).all()
        corpus = [DocSnippet(name=name, content=content or "") for name, content in rows]
        return call_with_retries(lambda: self.provider.search(question, corpus), self.policy)


def build_policy() -> RetryPolicy:
    return RetryPolicy(
        timeout_seconds=settings.provider_timeout_seconds,
        max_retries=settings.provider_max_retries,
        backoff_base_seconds=settings.provider_backoff_base_seconds,
        backoff_max_seconds=settings.provider_backoff_max_seconds,
    )


def get_answer_service() -> AnswerService:
    """FastAPI dependency. Tests replace it with app.dependency_overrides."""
    provider: KnowledgeProvider = LocalKnowledgeProvider()
    mode = settings.provider_fault_mode.lower()
    if mode in {"slow", "flaky", "down"}:
        provider = FaultInjectingProvider(provider, mode, settings.provider_timeout_seconds)
    return AnswerService(provider, build_policy())
