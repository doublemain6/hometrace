import uuid

from fastapi import APIRouter, BackgroundTasks, Depends, File, Query, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..config import settings
from ..db import get_db
from ..deps import get_current_user
from ..errors import fail
from ..models.registration import PhotoCrop, RegistrationJob
from ..schemas.registration import CandidateWrite, ConfirmRequest, CropCreate, JobCreate, MergeRequest
from ..services import photo_service as photos, registration_service as service, vision
from ..services.idempotency import lock_household, remember, replay

router = APIRouter(tags=["photo-registration"])


@router.get("/registration-capabilities")
def capabilities(user: dict = Depends(get_current_user)):
    return {"ai_available": vision.available(), "max_photos": 8, "max_photo_bytes": settings.max_photo_bytes,
            "formats": ["JPEG", "PNG", "WEBP"]}


@router.post("/photos", status_code=201)
def upload_photo(file: UploadFile = File(...), db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return photos.upload(db, user["household_id"], file.file.read(settings.max_photo_bytes + 1))


@router.get("/photos/{photo_id}")
def get_photo(photo_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return photos.photo_out(*photos.get_photo(db, user["household_id"], photo_id))


@router.get("/photos/{photo_id}/content")
def photo_content(photo_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    _, meta = photos.get_photo(db, user["household_id"], photo_id)
    path = photos.file_path(meta.storage_key)
    if not path.is_file():
        fail(404, "NOT_FOUND", "照片文件不存在")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/photos/{photo_id}/crops", status_code=201)
def create_crop(photo_id: uuid.UUID, req: CropCreate, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    household = user["household_id"]
    lock_household(db, household)
    operation, payload = f"photo-crop:{photo_id}", req.model_dump(mode="json")
    cached = replay(db, household, operation, req.idempotency_key, payload)
    if cached is not None:
        return cached
    files = []
    try:
        result = photos.crop_out(photos.crop(db, household, photo_id, req.bbox, files))
        remember(db, household, operation, req.idempotency_key, payload, result)
        db.commit()
        return result
    except Exception:
        db.rollback()
        photos.cleanup(files)
        raise


@router.get("/photo-crops/{crop_id}/content")
def crop_content(crop_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    crop = db.get(PhotoCrop, crop_id)
    if crop is None or crop.household_id != user["household_id"]:
        fail(404, "NOT_FOUND", "头像不存在")
    path = photos.file_path(crop.storage_key)
    if not path.is_file():
        fail(404, "NOT_FOUND", "头像文件不存在")
    return FileResponse(path, media_type="image/jpeg", headers={"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"})


@router.post("/registration-jobs", status_code=201)
def create_job(req: JobCreate, tasks: BackgroundTasks, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    result, start = service.create_job(db, user["household_id"], user["member_id"], req)
    if start:
        tasks.add_task(service.process_job, result["id"])
    return result


@router.get("/registration-jobs")
def list_jobs(limit: int = Query(20, ge=1, le=100), offset: int = Query(0, ge=0),
              db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    where = RegistrationJob.household_id == user["household_id"]
    jobs = db.scalars(select(RegistrationJob).where(where).order_by(RegistrationJob.created_at.desc())
                      .limit(limit).offset(offset)).all()
    return {"total": db.scalar(select(func.count()).select_from(RegistrationJob).where(where)),
            "results": [{"id": j.id, "status": j.status, "mode": j.mode, "created_at": j.created_at,
                         "photo_count": len(j.photo_ids), "candidate_count": len(j.candidates)} for j in jobs]}


@router.get("/registration-jobs/{job_id}")
def get_job(job_id: uuid.UUID, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    job = service.get_job(db, user["household_id"], job_id)
    service.expire_interrupted(db, job)
    return service.job_out(db, job)


@router.post("/registration-jobs/{job_id}/candidates", status_code=201)
def add_candidate(job_id: uuid.UUID, req: CandidateWrite, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.save_candidate(db, user["household_id"], job_id, req)


@router.put("/registration-jobs/{job_id}/candidates/{candidate_id}")
def update_candidate(job_id: uuid.UUID, candidate_id: uuid.UUID, req: CandidateWrite,
                     db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.save_candidate(db, user["household_id"], job_id, req, candidate_id)


@router.delete("/registration-jobs/{job_id}/candidates/{candidate_id}")
def delete_candidate(job_id: uuid.UUID, candidate_id: uuid.UUID, expected_version: int = Query(ge=0),
                     db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.delete_candidate(db, user["household_id"], job_id, candidate_id, expected_version)


@router.post("/registration-jobs/{job_id}/merge")
def merge(job_id: uuid.UUID, req: MergeRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.merge(db, user["household_id"], job_id, req)


@router.post("/registration-jobs/{job_id}/confirm")
def confirm(job_id: uuid.UUID, req: ConfirmRequest, db: Session = Depends(get_db), user: dict = Depends(get_current_user)):
    return service.confirm(db, user["household_id"], user["member_id"], job_id, req)
