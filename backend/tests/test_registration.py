import io
import json
import uuid
from contextlib import nullcontext
from datetime import datetime, timedelta, timezone
from pathlib import Path

import httpx
import pytest
from fastapi import HTTPException
from PIL import Image
from sqlalchemy import func, select

from app.config import settings
from app.constants import DEMO_HOUSEHOLD_ID
from app.models.core import Item, PositionHistory
from app.models.registration import Observation, PhotoCrop, RegistrationJob
from app.models.search_move import AiUsageLog
from app.services import registration_service, vision, item_service

API = "/api/v1"


def jpeg(orientation=None):
    image = Image.new("RGB", (120, 80), "red")
    image.paste(Image.new("RGB", (60, 80), "blue"), (60, 0))
    output = io.BytesIO()
    exif = Image.Exif()
    if orientation:
        exif[274] = orientation
        exif[270] = "private-test-metadata"
    image.save(output, format="JPEG", exif=exif)
    return output.getvalue()


def upload(client, **kwargs):
    response = client.post(f"{API}/photos", files={"file": ("sample.jpg", jpeg(), "image/jpeg")}, **kwargs)
    assert response.status_code == 201, response.text
    return response.json()


def job(client, photos, **kwargs):
    response = client.post(f"{API}/registration-jobs", json={"idempotency_key": str(uuid.uuid4()),
        "photo_ids": [p["id"] for p in photos], **kwargs})
    assert response.status_code == 201, response.text
    return response.json()


def candidate(client, task, photo, **values):
    response = client.post(f"{API}/registration-jobs/{task['id']}/candidates", json={
        "expected_version": task["version"], "photo_id": photo["id"], "bbox": [0, 0, .5, 1],
        "name": "红色盒子", "colors": ["red"], "shape": "方形", **values})
    assert response.status_code == 201, response.text
    return response.json()


def confirm_body(task):
    return {"idempotency_key": str(uuid.uuid4()), "expected_version": task["version"],
            "candidate_ids": [c["id"] for c in task["candidates"]]}


def test_upload_normalizes_orientation_and_removes_metadata(client):
    response = client.post(f"{API}/photos", files={"file": ("rotated.jpg", jpeg(6), "image/jpeg")})
    assert response.status_code == 201
    photo = response.json()
    assert (photo["width"], photo["height"]) == (80, 120)
    content = client.get(photo["url"])
    assert content.status_code == 200
    assert content.headers["cache-control"] == "private, no-store"
    with Image.open(io.BytesIO(content.content)) as image:
        assert image.getexif() == {}
        assert image.size == (80, 120)
    assert client.get(photo["url"], headers={"Authorization": "Bearer wrong"}).status_code == 401


def test_invalid_upload_size_and_pixels_rejected(client, monkeypatch):
    assert client.post(f"{API}/photos", files={"file": ("a.jpg", b"<script>not a picture</script>", "image/jpeg")}).status_code == 400
    monkeypatch.setattr(settings, "max_photo_bytes", 10)
    assert client.post(f"{API}/photos", files={"file": ("a.jpg", jpeg(), "image/jpeg")}).status_code == 413
    monkeypatch.setattr(settings, "max_photo_bytes", 1000000)
    monkeypatch.setattr(settings, "max_photo_pixels", 100)
    assert client.post(f"{API}/photos", files={"file": ("a.jpg", jpeg(), "image/jpeg")}).status_code == 400


@pytest.mark.parametrize("bbox", [[.8, 0, .2, 1], [0, 0, 2, 1], [0, 0, 1, 0], [0, -1, 1, 1], [0, 0, "NaN", 1]])
def test_invalid_crop_rejected(client, bbox):
    photo = upload(client)
    response = client.post(f"{API}/photos/{photo['id']}/crops", json={"idempotency_key": str(uuid.uuid4()), "bbox": bbox})
    assert response.status_code == 400


def test_real_crop_and_repeat_receipt(client):
    photo = upload(client)
    body = {"idempotency_key": str(uuid.uuid4()), "bbox": [0, 0, .5, 1]}
    response = client.post(f"{API}/photos/{photo['id']}/crops", json=body)
    assert response.status_code == 201
    crop = response.json()
    assert (crop["width"], crop["height"]) == (60, 80)
    with Image.open(io.BytesIO(client.get(crop["url"]).content)) as image:
        r, g, b = image.getpixel((10, 10))
        assert r > 200 and g < 50 and b < 50
    assert client.post(f"{API}/photos/{photo['id']}/crops", json=body).json() == crop


def test_pending_candidate_not_in_inventory_then_confirm_search_avatar_and_history(client, db):
    photo = upload(client)
    task = candidate(client, job(client, [photo]), photo)
    assert client.get(f"{API}/items").json()["total"] == 0
    body = confirm_body(task)
    response = client.post(f"{API}/registration-jobs/{task['id']}/confirm", json=body)
    assert response.status_code == 200, response.text
    result = response.json()
    assert len(result["items"]) == 1
    created = result["items"][0]
    assert client.get(created["avatar_url"]).status_code == 200
    assert client.post(f"{API}/search", json={"colors": ["red"], "name": "盒子"}).json()["total"] == 1
    history = client.get(f"{API}/items/{created['id']}/history").json()
    assert history[0]["evidence"]["source"] == "photo_registration"
    assert db.scalar(select(func.count()).select_from(Observation)) == 1
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json=body).json() == result
    assert client.get(f"{API}/items").json()["total"] == 1
    assert db.scalar(select(func.count()).select_from(PhotoCrop)) == 1
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json={**body, "idempotency_key": str(uuid.uuid4())}).status_code == 409


def test_merge_multiview_keeps_evidence_without_duplicate_item(client, db):
    p1, p2 = upload(client), upload(client)
    task = job(client, [p1, p2])
    task = candidate(client, task, p1)
    task = candidate(client, task, p2)
    response = client.post(f"{API}/registration-jobs/{task['id']}/merge", json={"expected_version": task["version"],
        "keep_id": task["candidates"][0]["id"], "source_ids": [task["candidates"][1]["id"]]})
    assert response.status_code == 200
    task = response.json()
    assert len(task["candidates"]) == 1 and len(task["candidates"][0]["regions"]) == 2
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json=confirm_body(task)).status_code == 200
    assert client.get(f"{API}/items").json()["total"] == 1
    assert db.scalar(select(func.count()).select_from(Observation)) == 2


def test_candidate_edit_delete_and_stale_version(client):
    photo = upload(client)
    task = candidate(client, job(client, [photo]), photo)
    cid, version = task["candidates"][0]["id"], task["version"]
    body = {"expected_version": version, "photo_id": photo["id"], "bbox": [.5, 0, 1, 1], "name": "蓝色盒子", "colors": ["blue"]}
    response = client.put(f"{API}/registration-jobs/{task['id']}/candidates/{cid}", json=body)
    assert response.status_code == 200
    assert response.json()["candidates"][0]["fields"]["name"] == "蓝色盒子"
    assert client.put(f"{API}/registration-jobs/{task['id']}/candidates/{cid}", json=body).status_code == 409
    task = response.json()
    response = client.delete(f"{API}/registration-jobs/{task['id']}/candidates/{cid}?expected_version={task['version']}")
    assert response.status_code == 200 and response.json()["candidates"] == []


def test_photo_job_and_crop_are_private_between_real_accounts(client):
    photo = upload(client)
    task = job(client, [photo])
    crop = client.post(f"{API}/photos/{photo['id']}/crops", json={"idempotency_key": str(uuid.uuid4()), "bbox": [0, 0, 1, 1]}).json()
    other = client.post(f"{API}/auth/register", json={"username": "photo_other", "password": "Other-test-password"}).json()
    headers = {"Authorization": "Bearer " + other["access_token"]}
    for path in (photo["url"], crop["url"], f"{API}/photos/{photo['id']}", f"{API}/registration-jobs/{task['id']}"):
        assert client.get(path, headers=headers).status_code == 404
    response = client.post(f"{API}/registration-jobs", headers=headers,
        json={"idempotency_key": str(uuid.uuid4()), "photo_ids": [photo["id"]]})
    assert response.status_code == 404
    assert client.get(f"{API}/registration-jobs", headers=headers).json()["total"] == 0
    assert client.post(f"{API}/items", headers=headers, json={"idempotency_key": str(uuid.uuid4()),
        "name": "不允许借用头像", "avatar_url": crop["url"]}).status_code == 404


def test_confirm_failure_rolls_back_items_and_removes_generated_crop(client, db, monkeypatch):
    photo = upload(client)
    task = candidate(client, job(client, [photo]), photo)
    before = set(Path(settings.photo_directory).glob("*.jpg"))
    def unavailable(*args):
        raise HTTPException(status_code=503, detail={"code": "AI_UNAVAILABLE", "message": "测试失败"})
    monkeypatch.setattr(item_service, "reindex", unavailable)
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json=confirm_body(task)).status_code == 503
    assert client.get(f"{API}/items").json()["total"] == 0
    assert db.scalar(select(func.count()).select_from(PhotoCrop)) == 0
    assert set(Path(settings.photo_directory).glob("*.jpg")) == before
    assert client.get(f"{API}/registration-jobs/{task['id']}").json()["status"] == "ready"


def test_unconfigured_ai_never_creates_fake_results(client):
    photo = upload(client)
    assert client.get(f"{API}/registration-capabilities").json()["ai_available"] is False
    response = client.post(f"{API}/registration-jobs", json={"idempotency_key": str(uuid.uuid4()), "photo_ids": [photo["id"]], "mode": "ai"})
    assert response.status_code == 503
    assert job(client, [photo])["candidates"] == []


def test_configured_vision_adapter_parses_coordinates_and_real_usage(client, db, monkeypatch):
    from app.services import ai_gateway
    photo = upload(client)
    monkeypatch.setattr(settings, "vision_provider", "openai-compatible")
    monkeypatch.setattr(settings, "vision_base_url", "http://127.0.0.1:11434/v1")
    monkeypatch.setattr(settings, "vision_model", "test-vision")
    original = httpx.Client
    seen = []
    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"choices": [{"message": {"content": json.dumps({"items": [{"name": "红盒", "bbox": [0, 0, .5, 1]}]})}}],
                                        "usage": {"prompt_tokens": 120, "completion_tokens": 30}})
    monkeypatch.setattr(ai_gateway.httpx, "Client", lambda **kwargs: original(transport=httpx.MockTransport(handler), **kwargs))
    # 只对本地模拟传输测试适配器，不请求真实云端。
    path = next(Path(settings.photo_directory).glob("*.jpg"))
    with ai_gateway.metered(db, DEMO_HOUSEHOLD_ID, "photo_extraction"):
        rows, usage = vision.extract(path, photo["id"])
    assert rows[0]["bbox"] == [0, 0, .5, 1]
    assert usage["request_tokens"] == 120 and usage["response_tokens"] == 30
    assert usage["status"] == "unpriced"
    assert seen[0]["messages"][0]["content"][1]["image_url"]["url"].startswith("data:image/jpeg;base64,")


def test_background_job_can_finish_without_registering_items(client, db, monkeypatch):
    photo = upload(client)
    monkeypatch.setattr(vision, "available", lambda: True)
    monkeypatch.setattr(registration_service, "SessionLocal", lambda: nullcontext(db))
    monkeypatch.setattr(vision, "extract", lambda path, pid: ([{"name": "识图候选", "photo_id": pid, "bbox": [0, 0, .5, 1]}],
        {"request_tokens": 10, "response_tokens": 5, "total_tokens": 15, "latency_ms": 1, "estimated_cost": 0, "status": "unpriced"}))
    task = job(client, [photo], mode="ai")
    task = client.get(f"{API}/registration-jobs/{task['id']}").json()
    assert task["status"] == "ready" and task["candidates"][0]["source"] == "vision"
    assert client.get(f"{API}/items").json()["total"] == 0
    assert db.scalar(select(AiUsageLog.total_tokens).where(AiUsageLog.feature == "photo_extraction")) == 15
    summary = client.get(f"{API}/ai-usage").json()
    assert summary["unpriced_calls"] == 1 and summary["cost_is_complete"] is False


def test_failed_and_interrupted_jobs_allow_manual_fallback(client, db, monkeypatch):
    photo = upload(client)
    monkeypatch.setattr(vision, "available", lambda: True)
    monkeypatch.setattr(registration_service, "SessionLocal", lambda: nullcontext(db))
    def fail_model(*args):
        raise RuntimeError("private-provider-diagnostic")
    monkeypatch.setattr(vision, "extract", fail_model)
    task = job(client, [photo], mode="ai")
    result = client.get(f"{API}/registration-jobs/{task['id']}").json()
    assert result["status"] == "failed" and result["candidates"] == []
    assert "private-provider-diagnostic" not in result["error"]
    assert job(client, [photo])["status"] == "ready"
    row = db.get(RegistrationJob, uuid.UUID(task["id"]))
    row.status, row.updated_at = "processing", datetime.now(timezone.utc) - timedelta(minutes=11)
    db.commit()
    assert client.get(f"{API}/registration-jobs/{task['id']}").json()["status"] == "failed"


def test_job_creation_retry_and_foreign_source_candidate_rejected(client):
    p1, p2 = upload(client), upload(client)
    body = {"idempotency_key": str(uuid.uuid4()), "photo_ids": [p1["id"]]}
    created = client.post(f"{API}/registration-jobs", json=body)
    assert created.status_code == 201
    assert client.post(f"{API}/registration-jobs", json=body).json() == created.json()
    assert client.get(f"{API}/registration-jobs").json()["total"] == 1
    assert client.post(f"{API}/registration-jobs", json={**body, "photo_ids": [p2["id"]]}).status_code == 409
    response = client.post(f"{API}/registration-jobs/{created.json()['id']}/candidates", json={
        "expected_version": 0, "photo_id": p2["id"], "bbox": [0, 0, 1, 1], "name": "错误来源"})
    assert response.status_code == 400


def test_confirm_selection_duplicate_and_stale_request_rejected(client):
    photo = upload(client)
    task = candidate(client, job(client, [photo]), photo)
    body = confirm_body(task)
    duplicate = {**body, "candidate_ids": body["candidate_ids"] * 2}
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json=duplicate).status_code == 400
    stale = {**body, "expected_version": 0}
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json=stale).status_code == 409
    assert client.get(f"{API}/items").json()["total"] == 0


def test_invalid_model_result_preserves_billable_usage(client, db, monkeypatch):
    photo = upload(client)
    monkeypatch.setattr(vision, "available", lambda: True)
    monkeypatch.setattr(registration_service, "SessionLocal", lambda: nullcontext(db))
    def invalid_result(*args):
        raise vision.VisionResultError({"request_tokens": 123, "response_tokens": 45, "total_tokens": 168,
                                       "latency_ms": 10, "estimated_cost": 0, "status": "unpriced"})
    monkeypatch.setattr(vision, "extract", invalid_result)
    task = job(client, [photo], mode="ai")
    assert client.get(f"{API}/registration-jobs/{task['id']}").json()["status"] == "failed"
    summary = client.get(f"{API}/ai-usage").json()
    assert summary["total_tokens"] == 168 and summary["cost_is_complete"] is False
