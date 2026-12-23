import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..schemas.suggestion import FeedbackRequest, LocationSuggestionRequest, LocationSuggestionResponse
from ..services.suggestion_service import set_feedback, suggest

router = APIRouter(prefix="/location-suggestions", tags=["suggestions"])


@router.post("", response_model=LocationSuggestionResponse)
def create_suggestion(req: LocationSuggestionRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return suggest(db, user["household_id"], req)


@router.patch("/{suggestion_id}/feedback")
def feedback(suggestion_id: uuid.UUID, req: FeedbackRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    if not set_feedback(db, suggestion_id, req.result, user["household_id"]):
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "推测记录不存在"})
    return {"ok": True}
