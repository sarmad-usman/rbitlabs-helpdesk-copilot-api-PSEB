from pathlib import Path
from uuid import uuid4

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlmodel import Session, select

from app.config import settings
from app.database import get_session
from app.models import Document, User
from app.security import allow_roles, current_user, require_api_key
from app.uploads import UploadRejected, validate_upload

router = APIRouter(prefix="/v1/documents", tags=["documents"], dependencies=[Depends(require_api_key)])


@router.post("", status_code=201)
async def upload_document(file: UploadFile = File(...), session: Session = Depends(get_session),
                          user: User = Depends(allow_roles("Editor", "Admin"))):
    max_bytes = settings.max_upload_mb * 1024 * 1024
    data = await file.read(max_bytes + 1)  # read one extra byte so oversize files are detected

    # 1) Validate everything BEFORE touching the disk.
    try:
        checked = validate_upload(file.filename, file.content_type, data, max_bytes)
    except UploadRejected as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail)

    # 2) Store under a random server-side name; the client's name is only kept for display.
    upload_dir = Path(settings.upload_dir).resolve()
    upload_dir.mkdir(parents=True, exist_ok=True)
    stored = f"{uuid4().hex}{checked.suffix}"
    destination = (upload_dir / stored).resolve()
    if destination.parent != upload_dir:
        raise HTTPException(status_code=400, detail="Invalid upload path")
    with open(destination, "xb") as handle:
        handle.write(data)

    # 3) Save the record; if that fails, do not leave an orphan file behind.
    try:
        doc = Document(original_name=checked.original_name, stored_name=stored,
                       content=checked.content[:200000], uploaded_by=user.username)
        session.add(doc)
        session.commit()
        session.refresh(doc)
    except Exception:
        session.rollback()
        destination.unlink(missing_ok=True)
        raise
    return {"id": doc.id, "filename": doc.original_name, "uploaded_by": doc.uploaded_by}


@router.get("")
def list_documents(session: Session = Depends(get_session), user: User = Depends(current_user)):
    docs = session.exec(select(Document).order_by(Document.id.desc())).all()
    return [{"id": d.id, "filename": d.original_name, "uploaded_by": d.uploaded_by, "created_at": d.created_at} for d in docs]
