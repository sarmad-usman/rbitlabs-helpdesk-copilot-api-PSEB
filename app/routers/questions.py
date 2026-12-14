from fastapi import APIRouter, Depends, HTTPException
from sqlmodel import Session, select
from app.database import get_session
from app.models import Question, User
from app.schemas import QuestionCreate, QuestionRead
from app.security import allow_roles, current_user, require_api_key

router = APIRouter(prefix="/v1/questions", tags=["questions"], dependencies=[Depends(require_api_key)])

@router.post("", response_model=QuestionRead, status_code=201)
def create_question(payload: QuestionCreate, session: Session = Depends(get_session),
                    user: User = Depends(allow_roles("Editor", "Admin"))):
    item = Question(title=payload.title, body=payload.body, owner=user.username)
    session.add(item); session.commit(); session.refresh(item)
    return item

@router.get("", response_model=list[QuestionRead])
def list_questions(session: Session = Depends(get_session), user: User = Depends(current_user)):
    return session.exec(select(Question).order_by(Question.id.desc())).all()

@router.get("/{question_id}", response_model=QuestionRead)
def get_question(question_id: int, session: Session = Depends(get_session), user: User = Depends(current_user)):
    item = session.get(Question, question_id)
    if not item: raise HTTPException(status_code=404, detail="Question not found")
    return item

@router.delete("/{question_id}", status_code=204)
def delete_question(question_id: int, session: Session = Depends(get_session),
                    user: User = Depends(allow_roles("Editor", "Admin"))):
    item = session.get(Question, question_id)
    if not item: raise HTTPException(status_code=404, detail="Question not found")
    if user.role != "Admin" and item.owner != user.username:
        raise HTTPException(status_code=403, detail="You can delete only your own questions")
    session.delete(item); session.commit()
