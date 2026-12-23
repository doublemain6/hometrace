import uuid

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..models.search_move import MoveSession
from ..schemas.move import (
    ConfirmationsRequest,
    ConfirmationsResponse,
    MoveCreateRequest,
    MoveSessionOut,
    ObservationRequest,
    ObservationResponse,
)
from ..services import move_service

router = APIRouter(prefix="/moves", tags=["moves"])


def _get_session(db: Session, household_id: uuid.UUID, move_id: uuid.UUID) -> MoveSession:
    session = db.get(MoveSession, move_id)
    if session is None or session.household_id != household_id:
        raise HTTPException(status_code=404, detail={"code": "NOT_FOUND", "message": "搬家任务不存在"})
    return session


@router.post("", response_model=MoveSessionOut, status_code=201)
def create_move(req: MoveCreateRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    session = move_service.create_session(db, user["household_id"], req, user["member_id"])
    return move_service.get_session_out(db, session, with_items=False)


@router.get("", response_model=list[MoveSessionOut])
def list_moves(db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return move_service.list_sessions(db, user["household_id"])


@router.get("/{move_id}", response_model=MoveSessionOut)
def get_move(move_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    session = _get_session(db, user["household_id"], move_id)
    return move_service.get_session_out(db, session, with_items=True)


@router.patch("/{move_id}", response_model=MoveSessionOut)
def update_move(move_id: uuid.UUID, body: dict, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    session = _get_session(db, user["household_id"], move_id)
    if "status" in body:
        session.status = body["status"]
    db.commit()
    return move_service.get_session_out(db, session, with_items=False)


@router.post("/{move_id}/observations", response_model=ObservationResponse)
def submit_observations(move_id: uuid.UUID, req: ObservationRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    session = _get_session(db, user["household_id"], move_id)
    return move_service.submit_observations(db, user["household_id"], session, req)


@router.post("/{move_id}/confirmations", response_model=ConfirmationsResponse)
def confirm(move_id: uuid.UUID, req: ConfirmationsRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    session = _get_session(db, user["household_id"], move_id)
    return move_service.confirm(db, user["household_id"], session, req, user["member_id"])
