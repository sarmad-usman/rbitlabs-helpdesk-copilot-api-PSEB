from pathlib import Path
from uuid import uuid4
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session, select
from app.config import settings
from app.database import get_session
from app.models import Document, User
from app.security import allow_roles, current_user, require_api_key

router = APIRouter(prefix="/v1/documents", tags=["documents"], dependencies=[Depends(require_api_key)])
UPLOAD_DIR = Path("uploads").resolve()
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
ALLOWED = {".txt", ".md", ".pdf"}

@router.post("", status_code=201)
async def upload_document(file: UploadFile = File(...), session: Session = Depends(get_session),
                          user: User = Depends(allow_roles("Editor", "Admin"))):
    original = Path(file.filename or "").name
    suffix = Path(original).suffix.lower()
    if suffix not in ALLOWED:
        raise HTTPException(status_code=415, detail="Only TXT, MD, and PDF files are accepted")
    data = await file.read(settings.max_upload_mb * 1024 * 1024 + 1)
    if len(data) > settings.max_upload_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail="File exceeds configured upload limit")
    stored = f"{uuid4().hex}{suffix}"
    destination = (UPLOAD_DIR / stored).resolve()
    if destination.parent != UPLOAD_DIR:
        raise HTTPException(status_code=400, detail="Invalid upload path")
    destination.write_bytes(data)
    if suffix == ".pdf":
        content = f"PDF document uploaded ({len(data)} bytes). Text extraction is not enabled in this demo."
    else:
        try: content = data.decode("utf-8")
        except UnicodeDecodeError:
            destination.unlink(missing_ok=True)
            raise HTTPException(status_code=400, detail="Text files must use UTF-8 encoding")
    doc = Document(original_name=original, stored_name=stored, content=content[:200000], uploaded_by=user.username)
    session.add(doc); session.commit(); session.refresh(doc)
    return {"id": doc.id, "filename": doc.original_name, "uploaded_by": doc.uploaded_by}

@router.get("")
def list_documents(session: Session = Depends(get_session), user: User = Depends(current_user)):
    docs = session.exec(select(Document).order_by(Document.id.desc())).all()
    return [{"id": d.id, "filename": d.original_name, "uploaded_by": d.uploaded_by, "created_at": d.created_at} for d in docs]
