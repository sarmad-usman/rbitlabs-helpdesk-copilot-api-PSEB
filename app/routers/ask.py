from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session

from app.database import get_session
from app.models import User
from app.providers import AnswerService, ProviderError, ProviderTimeout, get_answer_service
from app.schemas import AskRequest, AskResponse
from app.security import current_user, require_api_key

router = APIRouter(prefix="/v1", tags=["AI assistance"], dependencies=[Depends(require_api_key)])


def _answer_or_http_error(service: AnswerService, question: str, session: Session):
    """Run the provider and translate failures into safe public errors.

    504 = the provider timed out on every attempt, 503 = it was unavailable.
    Neither response includes internal details; Retry-After tells clients when to try again.
    """
    try:
        return service.answer(question, session)
    except ProviderTimeout:
        raise HTTPException(status_code=504, detail="Knowledge provider timed out. Please try again shortly.",
                            headers={"Retry-After": "5"})
    except ProviderError:
        raise HTTPException(status_code=503, detail="Knowledge provider temporarily unavailable",
                            headers={"Retry-After": "5"})


@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, session: Session = Depends(get_session), user: User = Depends(current_user),
        service: AnswerService = Depends(get_answer_service)):
    answer, sources = _answer_or_http_error(service, payload.question, session)
    return AskResponse(answer=answer, sources=sources)


@router.post("/ask/stream")
def ask_stream(payload: AskRequest, session: Session = Depends(get_session), user: User = Depends(current_user),
               service: AnswerService = Depends(get_answer_service)):
    answer, sources = _answer_or_http_error(service, payload.question, session)

    def events():
        yield "event: sources\ndata: " + ", ".join(sources) + "\n\n"
        for start in range(0, len(answer), 90):
            chunk = answer[start:start + 90].replace("\n", " ")
            yield "event: token\ndata: " + chunk + "\n\n"
        yield "event: done\ndata: complete\n\n"

    return StreamingResponse(events(), media_type="text/event-stream")
