import uuid
from datetime import datetime, timedelta, timezone

from fastapi.encoders import jsonable_encoder

from ..db import SessionLocal
from ..errors import fail
from ..models.registration import Observation, RegistrationJob
from ..models.move_plan import MovePhotoJob
from ..models.search_move import MoveSession
from ..models.search_move import AiUsageLog
from ..schemas.registration import CandidateFields
from ..config import settings
from . import item_service, photo_service, vision
from .idempotency import lock_household, remember, replay
from .space_service import get_space
from .ai_gateway import mark_failed, metered


def get_job(db, household_id, job_id):
    job = db.get(RegistrationJob, job_id)
    if job is None or job.household_id != household_id:
        fail(404, "NOT_FOUND", "登记任务不存在")
    return job


def editable(db, household_id, job_id, version):
    lock_household(db, household_id)
    job = get_job(db, household_id, job_id)
    db.refresh(job)
    if job.status != "ready" or job.version != version:
        fail(409, "CONFLICT", "登记任务已变化或不处于可编辑状态，请刷新", current_version=job.version)
    return job


def job_out(db, job):
    binding = db.get(MovePhotoJob, job.id)
    return {"id": str(job.id), "status": job.status, "mode": job.mode, "version": job.version,
            "move_session_id": str(binding.move_session_id) if binding else None,
            "current_space_id": str(job.current_space_id) if job.current_space_id else None,
            "photos": [photo_service.photo_out(*photo_service.get_photo(db, job.household_id, uuid.UUID(pid))) for pid in job.photo_ids],
            "candidates": job.candidates, "item_ids": job.item_ids, "error": job.error,
            "created_at": job.created_at, "updated_at": job.updated_at}


def create_job(db, household_id, member_id, req):
    lock_household(db, household_id)
    payload = req.model_dump(mode="json")
    cached = replay(db, household_id, "registration-create", req.idempotency_key, payload)
    if cached is not None:
        return cached, False
    for pid in req.photo_ids:
        photo_service.get_photo(db, household_id, pid)
    if req.current_space_id:
        get_space(db, household_id, req.current_space_id)
    if req.mode == "ai" and not vision.available():
        fail(503, "AI_UNAVAILABLE", "识图服务未配置，请使用手动框选")
    if req.move_session_id:
        move = db.get(MoveSession, req.move_session_id)
        if move is None or move.household_id != household_id:
            fail(404, "NOT_FOUND", "搬家任务不存在")
        if move.status in {"completed", "cancelled"}:
            fail(409, "CONFLICT", "已结束的搬家任务不能继续识别")
    job = RegistrationJob(household_id=household_id, member_id=member_id,
                          current_space_id=req.current_space_id, photo_ids=[str(p) for p in req.photo_ids],
                          mode=req.mode, status="queued" if req.mode == "ai" else "ready")
    db.add(job)
    db.flush()
    if req.move_session_id:
        db.add(MovePhotoJob(registration_job_id=job.id, move_session_id=req.move_session_id))
        db.flush()
    result = job_out(db, job)
    remember(db, household_id, "registration-create", req.idempotency_key, payload, result)
    db.commit()
    return result, req.mode == "ai"


def make_candidate(req, job, source="manual"):
    values = req.model_dump(mode="json")
    photo_id, bbox = values.pop("photo_id"), values.pop("bbox")
    values.pop("expected_version", None)
    if photo_id not in job.photo_ids:
        fail(400, "INVALID_REQUEST", "候选照片不在本任务中")
    if values.get("current_space_id") is None and job.current_space_id:
        values["current_space_id"] = str(job.current_space_id)
    return {"id": str(uuid.uuid4()), "photo_id": photo_id, "bbox": bbox, "fields": values,
            "source": source, "regions": [{"photo_id": photo_id, "bbox": bbox}]}


def save_candidate(db, household_id, job_id, req, candidate_id=None):
    job = editable(db, household_id, job_id, req.expected_version)
    if req.current_space_id:
        get_space(db, household_id, req.current_space_id)
    row = make_candidate(req, job)
    rows = list(job.candidates)
    if candidate_id is None:
        if len(rows) >= 100:
            fail(400, "INVALID_REQUEST", "每次登记最多100个候选")
        rows.append(row)
    else:
        old = next((c for c in rows if c["id"] == str(candidate_id)), None)
        if old is None:
            fail(404, "NOT_FOUND", "候选不存在")
        other_regions = [r for r in old["regions"] if r != {"photo_id": old["photo_id"], "bbox": old["bbox"]}]
        row.update(id=old["id"], source=old["source"], regions=row["regions"] + other_regions)
        rows = [row if c["id"] == str(candidate_id) else c for c in rows]
    job.candidates, job.version = rows, job.version + 1
    db.commit()
    return job_out(db, job)


def delete_candidate(db, household_id, job_id, candidate_id, version):
    job = editable(db, household_id, job_id, version)
    rows = [c for c in job.candidates if c["id"] != str(candidate_id)]
    if len(rows) == len(job.candidates):
        fail(404, "NOT_FOUND", "候选不存在")
    job.candidates, job.version = rows, job.version + 1
    db.commit()
    return job_out(db, job)


def merge(db, household_id, job_id, req):
    job = editable(db, household_id, job_id, req.expected_version)
    rows = {c["id"]: c for c in job.candidates}
    ids = [str(req.keep_id), *map(str, req.source_ids)]
    if any(cid not in rows for cid in ids):
        fail(404, "NOT_FOUND", "候选不存在")
    keep = dict(rows[ids[0]])
    regions = []
    for cid in ids:
        for region in rows[cid]["regions"]:
            if region not in regions:
                regions.append(region)
    keep["regions"] = regions
    sources = set(ids[1:])
    job.candidates = [keep if c["id"] == ids[0] else c for c in job.candidates if c["id"] not in sources]
    job.version += 1
    db.commit()
    return job_out(db, job)


def confirm(db, household_id, member_id, job_id, req):
    lock_household(db, household_id)
    job = get_job(db, household_id, job_id)
    if db.get(MovePhotoJob, job_id):
        fail(409, "CONFLICT", "这是搬家核验候选，请在搬家任务中确认，不会新建重复物品")
    operation, payload = f"registration-confirm:{job_id}", req.model_dump(mode="json")
    cached = replay(db, household_id, operation, req.idempotency_key, payload)
    if cached is not None:
        return cached
    job = editable(db, household_id, job_id, req.expected_version)
    rows = {c["id"]: c for c in job.candidates}
    if any(str(cid) not in rows for cid in req.candidate_ids):
        fail(404, "NOT_FOUND", "确认列表包含不存在的候选")
    files, results = [], []
    try:
        for cid in req.candidate_ids:
            row = rows[str(cid)]
            parsed = CandidateFields.model_validate({**row["fields"], "photo_id": row["photo_id"], "bbox": row["bbox"]})
            crop = photo_service.crop(db, household_id, parsed.photo_id, parsed.bbox, files)
            values = parsed.model_dump(exclude={"photo_id", "bbox"})
            values["avatar_url"] = photo_service.crop_out(crop)["url"]
            record = item_service.create_record(db, household_id, member_id, values,
                       {"source": "photo_registration", "job_id": str(job_id), "candidate_id": str(cid), "regions": row["regions"]})
            for region in row["regions"]:
                db.add(Observation(household_id=household_id, item_id=record.id, photo_id=uuid.UUID(region["photo_id"]),
                                   registration_job_id=job.id, bbox=region["bbox"], source=row["source"]))
            results.append(item_service.as_dict(db, record))
        job.status, job.item_ids, job.version = "confirmed", [str(r["id"]) for r in results], job.version + 1
        response = {"job_id": str(job.id), "status": "confirmed", "items": results}
        remember(db, household_id, operation, req.idempotency_key, payload, response)
        db.commit()
        return jsonable_encoder(response)
    except Exception:
        db.rollback()
        photo_service.cleanup(files)
        raise


def process_job(job_id):
    """FastAPI 后台任务。照片不会因为查询任务或重试 GET 再次发送给模型。"""
    with SessionLocal() as db:
        job = db.get(RegistrationJob, uuid.UUID(str(job_id)))
        if job is None:
            return
        lock_household(db, job.household_id)
        db.refresh(job)
        if job.status != "queued":
            return
        job.status = "processing"
        db.commit()
        try:
            candidates = []
            for pid in job.photo_ids:
                _, meta = photo_service.get_photo(db, job.household_id, uuid.UUID(pid))
                path = photo_service.file_path(meta.storage_key)
                db.commit()  # 不在远程调用期间占用行锁。
                with metered(db, job.household_id, "photo_extraction") as meter:
                    extracted, usage = vision.extract(path, pid)
                if not meter["logs"]:
                    db.add(AiUsageLog(household_id=job.household_id, feature="photo_extraction", provider="openai-compatible",
                                      model=settings.vision_model, **usage))
                db.commit()
                for value in extracted:
                    parsed = CandidateFields.model_validate(value)
                    candidates.append(make_candidate(parsed, job, "vision"))
                if len(candidates) > 100:
                    raise ValueError("候选数量超出限制")
            lock_household(db, job.household_id)
            db.refresh(job)
            if job.status == "processing":
                job.candidates, job.status, job.version = candidates, "ready", job.version + 1
                db.commit()
        except Exception as error:
            db.rollback()
            lock_household(db, job.household_id)
            db.refresh(job)
            if job.status == "processing":
                job.status, job.error = "failed", "识别未完成，可切换手动框选；不会自动重新调用模型。"
                usage = {**error.usage, "status": "failed"} if isinstance(error, vision.VisionResultError) else {"status": "failed"}
                if "meter" in locals() and meter["logs"]:
                    mark_failed(meter, "vision_request_failed")
                else:
                    db.add(AiUsageLog(household_id=job.household_id, feature="photo_extraction", provider="openai-compatible",
                                      model=settings.vision_model, error="vision_request_failed", **usage))
                db.commit()


def expire_interrupted(db, job):
    if job.status in {"queued", "processing"} and job.updated_at < datetime.now(timezone.utc) - timedelta(minutes=10):
        lock_household(db, job.household_id)
        db.refresh(job)
        if job.status in {"queued", "processing"} and job.updated_at < datetime.now(timezone.utc) - timedelta(minutes=10):
            job.status, job.error = "failed", "识别任务已中断，可重新建立手动登记任务。"
            db.commit()
