from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlmodel import Session
from app.database import get_session
from app.models import User
from app.schemas import AskRequest, AskResponse
from app.security import current_user, require_api_key
from app.providers import provider, ProviderError

router = APIRouter(prefix="/v1", tags=["AI assistance"], dependencies=[Depends(require_api_key)])

@router.post("/ask", response_model=AskResponse)
def ask(payload: AskRequest, session: Session = Depends(get_session), user: User = Depends(current_user)):
    try:
        answer, sources = provider.answer(payload.question, session)
        return AskResponse(answer=answer, sources=sources)
    except ProviderError:
        raise HTTPException(status_code=503, detail="Knowledge provider temporarily unavailable")

@router.post("/ask/stream")
def ask_stream(payload: AskRequest, session: Session = Depends(get_session), user: User = Depends(current_user)):
    try:
        answer, sources = provider.answer(payload.question, session)
    except ProviderError:
        raise HTTPException(status_code=503, detail="Knowledge provider temporarily unavailable")
    def events():
        yield "event: sources\ndata: " + ", ".join(sources) + "\n\n"
        for start in range(0, len(answer), 90):
            chunk = answer[start:start+90].replace("\n", " ")
            yield "event: token\ndata: " + chunk + "\n\n"
        yield "event: done\ndata: complete\n\n"
    return StreamingResponse(events(), media_type="text/event-stream")
