from datetime import datetime, timezone
from sqlmodel import Session, select
from app.models import Job

def run_report_job(job_id: int, database_url: str):
    # The job worker is intentionally isolated from the request lifecycle.
    from sqlmodel import create_engine
    from app.models import SQLModel
    connect_args = {"check_same_thread": False} if database_url.startswith("sqlite") else {}
    engine = create_engine(database_url, connect_args=connect_args)
    with Session(engine) as session:
        job = session.get(Job, job_id)
        if not job:
            return
        job.status = "running"
        session.add(job)
        session.commit()
        questions_count = 0
        try:
            from app.models import Question
            questions_count = len(session.exec(select(Question)).all())
            job.result = f"Orbit Labs helpdesk report generated. Questions in database: {questions_count}."
            job.status = "completed"
        except Exception:
            job.status = "failed"
            job.result = "Report generation failed. Check server logs."
        job.finished_at = datetime.now(timezone.utc)
        session.add(job)
        session.commit()
