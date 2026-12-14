import time
from sqlmodel import Session, select
from app.models import Document

class ProviderError(Exception):
    pass

class LocalKnowledgeProvider:
    """Small deterministic retrieval adapter for the Orbit Labs demo."""
    def __init__(self, timeout_seconds: float = 2.0, retries: int = 2):
        self.timeout_seconds = timeout_seconds
        self.retries = retries

    def answer(self, question: str, session: Session) -> tuple[str, list[str]]:
        last_error = None
        for attempt in range(self.retries + 1):
            started = time.monotonic()
            try:
                docs = session.exec(select(Document)).all()
                terms = {w.lower().strip(".,?!:;") for w in question.split() if len(w) > 2}
                matches = []
                for doc in docs:
                    text = doc.content or ""
                    score = sum(1 for term in terms if term in text.lower())
                    if score:
                        matches.append((score, doc))
                matches.sort(key=lambda item: item[0], reverse=True)
                if time.monotonic() - started > self.timeout_seconds:
                    raise TimeoutError("Knowledge retrieval timed out")
                if not matches:
                    return ("I could not find supporting information in the uploaded Orbit Labs knowledge documents. Please upload a relevant document or contact the IT team.", [])
                selected = matches[:3]
                excerpts = [f"[{doc.original_name}] {doc.content[:700]}" for _, doc in selected]
                return ("Based on the available Orbit Labs knowledge documents:\n" + "\n".join(excerpts),
                        [doc.original_name for _, doc in selected])
            except Exception as exc:
                last_error = exc
                if attempt < self.retries:
                    time.sleep(0.05 * (attempt + 1))
        raise ProviderError("Knowledge provider unavailable") from last_error

provider = LocalKnowledgeProvider()
