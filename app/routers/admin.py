from pathlib import Path
from fastapi import APIRouter, Depends
from sqlmodel import Session, select
from app.database import get_session
from app.models import Job, User, Document
from app.security import allow_roles, require_api_key

router = APIRouter(prefix="/v1/admin", tags=["administration"], dependencies=[Depends(require_api_key)])

@router.post("/cleanup")
def cleanup(session: Session = Depends(get_session), user: User = Depends(allow_roles("Admin"))):
    stale = session.exec(select(Job).where(Job.status.in_(["queued", "running"]))).all()
    for job in stale:
        job.status = "failed"
        job.result = "Marked failed by administrative cleanup."
        session.add(job)
    session.commit()
    return {"marked_failed": len(stale)}
