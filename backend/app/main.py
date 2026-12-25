from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from sqlalchemy import text
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import models  # noqa: F401  确保所有模型注册到 Base.metadata
from .db import Base, engine
from .routers import ai_usage, auth, items, moves, registration, search, spaces, suggestions
from .routers import ai_settings
from .seed import ensure_seed
from .config import settings
from .services.auth_service import signing_key


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Development uses create_all; serialize first startup across API processes.
    with engine.begin() as connection:
        connection.execute(text("SELECT pg_advisory_xact_lock(718246902)"))
        Base.metadata.create_all(bind=connection)
    signing_key()
    if settings.seed_demo:
        ensure_seed()
    yield


app = FastAPI(title="HomeTrace API", version="0.1.0", lifespan=lifespan)


@app.exception_handler(HTTPException)
async def http_error(request: Request, exc: HTTPException):
    detail = exc.detail if isinstance(exc.detail, dict) else {"message": str(exc.detail)}
    return JSONResponse(status_code=exc.status_code, headers=exc.headers, content={"error": {
        "code": detail.get("code", "INVALID_REQUEST"), "message": detail.get("message", "请求失败"),
        "details": jsonable_encoder(detail.get("details", {})),
    }})


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError):
    errors = [{"loc": list(error["loc"]), "message": error["msg"], "type": error["type"]} for error in exc.errors()]
    return JSONResponse(status_code=400, content={"error": {
        "code": "INVALID_REQUEST", "message": "请求参数不正确", "details": {"errors": errors},
    }})

app.include_router(search.router, prefix="/api/v1")
app.include_router(suggestions.router, prefix="/api/v1")
app.include_router(moves.router, prefix="/api/v1")
app.include_router(ai_usage.router, prefix="/api/v1")
app.include_router(spaces.router, prefix="/api/v1")
app.include_router(items.router, prefix="/api/v1")
app.include_router(auth.router, prefix="/api/v1")
app.include_router(registration.router, prefix="/api/v1")
app.include_router(ai_settings.router, prefix="/api/v1")


@app.get("/health")
def health():
    return {"status": "ok"}
