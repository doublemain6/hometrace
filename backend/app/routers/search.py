from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from ..db import get_db
from ..deps import get_current_user
from ..schemas.search import SearchRequest, SearchResponse
from ..services.search_service import search

router = APIRouter(prefix="/search", tags=["search"])


@router.post("", response_model=SearchResponse)
def search_items(req: SearchRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return search(db, user["household_id"], req)
