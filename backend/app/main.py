from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import models  # noqa: F401  确保所有模型注册到 Base.metadata
from .db import Base, engine
from .routers import ai_usage, moves, search, suggestions
from .seed import ensure_seed


@asynccontextmanager
async def lifespan(app: FastAPI):
    Base.metadata.create_all(bind=engine)
    ensure_seed()
    yield


app = FastAPI(title="HomeTrace API", version="0.1.0", lifespan=lifespan)

app.include_router(search.router, prefix="/api/v1")
app.include_router(suggestions.router, prefix="/api/v1")
app.include_router(moves.router, prefix="/api/v1")
app.include_router(ai_usage.router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}
