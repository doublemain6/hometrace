import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..schemas.inventory import HistoryOut, ItemCreate, ItemList, ItemMove, ItemOut, ItemPatch, ItemBatchMove
from ..services import item_service as service

router = APIRouter(prefix="/items", tags=["items"])


@router.get("", response_model=ItemList)
def list_items(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
               space_id: uuid.UUID | None = None, q: str | None = Query(None, max_length=200),
               db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.list_items(db, user["household_id"], limit, offset, space_id, q)


@router.post("", response_model=ItemOut, status_code=201)
def create_item(req: ItemCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.create_item(db, user["household_id"], user["member_id"], req)


@router.post("/batch-move", response_model=ItemList)
def batch_move(req: ItemBatchMove, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.batch_relocate(db, user["household_id"], user["member_id"], req)


@router.get("/{item_id}", response_model=ItemOut)
def get_item(item_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.as_dict(db, service.get_item(db, user["household_id"], item_id))


@router.patch("/{item_id}", response_model=ItemOut)
def update_item(item_id: uuid.UUID, req: ItemPatch, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.update_item(db, user["household_id"], user["member_id"], item_id, req)


@router.post("/{item_id}/move", response_model=ItemOut)
def move_item(item_id: uuid.UUID, req: ItemMove, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.relocate(db, user["household_id"], user["member_id"], item_id, req)


@router.get("/{item_id}/history", response_model=list[HistoryOut])
def get_history(item_id: uuid.UUID, limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.history(db, user["household_id"], item_id, limit, offset)


@router.delete("/{item_id}", status_code=204)
def delete_item(item_id: uuid.UUID, expected_version: int = Query(ge=0),
                db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    service.delete_item(db, user["household_id"], item_id, expected_version)
    return Response(status_code=204)
