from fastapi import APIRouter, Depends, Form, HTTPException
from sqlmodel import Session, select
from app.database import get_session
from app.models import User
from app.schemas import TokenResponse
from app.security import verify_password, create_access_token

router = APIRouter(prefix="/v1/auth", tags=["authentication"])

@router.post("/token", response_model=TokenResponse)
def login(username: str = Form(...), password: str = Form(...), session: Session = Depends(get_session)):
    user = session.exec(select(User).where(User.username == username)).first()
    if not user or not verify_password(password, user.password_hash):
        raise HTTPException(status_code=401, detail="Incorrect username or password")
    return TokenResponse(access_token=create_access_token(user.username, user.role))
