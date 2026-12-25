import uuid

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..schemas.inventory import SpaceCreate, SpaceList, SpaceNode, SpaceOut, SpacePatch
from ..services import space_service as service
from ..schemas.space_map import MapOut, MapSave
from ..services import space_map_service

router = APIRouter(prefix="/spaces", tags=["spaces"])


@router.get("", response_model=SpaceList)
def list_spaces(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
                db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.list_spaces(db, user["household_id"], limit, offset)


@router.get("/tree", response_model=list[SpaceNode])
def get_tree(db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.tree(db, user["household_id"])


@router.post("", response_model=SpaceOut, status_code=201)
def create_space(req: SpaceCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.create_space(db, user["household_id"], req)


@router.get("/{space_id}", response_model=SpaceOut)
def get_space(space_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.as_dict(db, service.get_space(db, user["household_id"], space_id))


@router.get("/{space_id}/map", response_model=MapOut)
def get_map(space_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return space_map_service.read_map(db, user["household_id"], space_id)


@router.put("/{space_id}/map", response_model=MapOut)
def save_map(space_id: uuid.UUID, req: MapSave, db: Session = Depends(get_db),
             user: dict = Depends(get_current_user)):
    return space_map_service.save_map(db, user["household_id"], space_id, req)


@router.patch("/{space_id}", response_model=SpaceOut)
def update_space(space_id: uuid.UUID, req: SpacePatch, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.update_space(db, user["household_id"], space_id, req)


@router.delete("/{space_id}", status_code=204)
def delete_space(space_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    service.delete_space(db, user["household_id"], space_id)
    return Response(status_code=204)
