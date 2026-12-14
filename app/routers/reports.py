from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException
from sqlmodel import Session, select
from app.config import settings
from app.database import get_session
from app.models import Job, User
from app.schemas import JobRead
from app.security import allow_roles, current_user, require_api_key
from app.services import run_report_job

router = APIRouter(prefix="/v1", tags=["background jobs"], dependencies=[Depends(require_api_key)])

@router.post("/reports", response_model=JobRead, status_code=202)
def create_report(background: BackgroundTasks, idempotency_key: str = Header(..., alias="Idempotency-Key"),
                  session: Session = Depends(get_session), user: User = Depends(allow_roles("Editor", "Admin"))):
    if len(idempotency_key) < 8 or len(idempotency_key) > 100:
        raise HTTPException(status_code=400, detail="Idempotency-Key must be 8-100 characters")
    existing = session.exec(select(Job).where(Job.idempotency_key == idempotency_key)).first()
    if existing: return existing
    job = Job(idempotency_key=idempotency_key)
    session.add(job); session.commit(); session.refresh(job)
    background.add_task(run_report_job, job.id, settings.database_url)
    return job

@router.get("/jobs/{job_id}", response_model=JobRead)
def get_job(job_id: int, session: Session = Depends(get_session), user: User = Depends(current_user)):
    job = session.get(Job, job_id)
    if not job: raise HTTPException(status_code=404, detail="Job not found")
    return job
