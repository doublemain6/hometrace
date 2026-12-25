import uuid
from test_inventory import space, item
from test_registration import upload, job, candidate

API = "/api/v1"


def create_move(client, source, **values):
    response = client.post(f"{API}/moves", json={"name": "完整搬家", "source_space_id": source, "new_home_name": "新家", **values})
    assert response.status_code == 201, response.text
    return response.json()


def test_source_scope_new_home_and_photo_candidates_do_not_duplicate_inventory(client):
    old = space(client, "旧家", "home")
    drawer = space(client, "旧抽屉", "drawer", old["id"])
    other = space(client, "不搬的住处", "home")
    first = item(client, drawer["id"], name="红色盒子", shape="方形")
    item(client, drawer["id"], name="剪刀", shape="细长")
    item(client, other["id"], name="其他住处物品")
    move = create_move(client, old["id"])
    details = client.get(f"{API}/moves/{move['id']}").json()
    assert details["summary"]["total"] == 2 and details["target_space_path"] == "测试家庭 / 新家"
    photo = upload(client)
    raw = client.post(f"{API}/moves/{move['id']}/observations", json={"photo_ids": [photo["id"]]}).json()
    assert raw["status"] == "manual_required" and not raw["matches"]
    task = candidate(client, job(client, [photo]), photo, name="红色盒子", quantity=2)
    request = {"idempotency_key": str(uuid.uuid4()), "registration_job_id": task["id"],
               "expected_job_version": task["version"], "target_space_id": move["target_space_id"]}
    result = client.post(f"{API}/moves/{move['id']}/observations", json=request)
    assert result.status_code == 200, result.text
    assert client.post(f"{API}/moves/{move['id']}/observations", json=request).json() == result.json()
    match = result.json()["matches"][0]
    assert client.post(f"{API}/registration-jobs/{task['id']}/confirm", json={
        "expected_version": task["version"], "idempotency_key": str(uuid.uuid4()),
        "candidate_ids": [task["candidates"][0]["id"]]}).status_code == 409
    assert match["item_id"] == first["id"] and match["quantity_warning"]
    assert result.json()["unverified_count"] == 1
    assert client.get(f"{API}/items").json()["total"] == 3
    assert client.get(f"{API}/items/{first['id']}").json()["current_space_id"] == drawer["id"]
    assert client.patch(f"{API}/moves/{move['id']}", json={"status": "completed"}).status_code == 409
    confirmation = {"idempotency_key": str(uuid.uuid4()), "confirmations": [{
        "move_item_id": match["move_item_id"], "result": "found", "item_id": first["id"],
        "new_space_id": move["target_space_id"], "expected_version": 0, "evidence": match["evidence"], "quantity_checked": True}]}
    unchecked = {"idempotency_key": str(uuid.uuid4()), "confirmations": [{**confirmation["confirmations"][0], "quantity_checked": False}]}
    assert client.post(f"{API}/moves/{move['id']}/confirmations", json=unchecked).json()["rejected"][0]["reason"] == "QUANTITY_REVIEW_REQUIRED"
    confirmed = client.post(f"{API}/moves/{move['id']}/confirmations", json=confirmation)
    assert confirmed.status_code == 200 and len(confirmed.json()["confirmed"]) == 1
    assert client.post(f"{API}/moves/{move['id']}/confirmations", json=confirmation).json() == confirmed.json()
    assert client.get(f"{API}/items").json()["total"] == 3
    assert client.get(f"{API}/items/{first['id']}").json()["current_space_id"] == move["target_space_id"]
    history = client.get(f"{API}/items/{first['id']}/history").json()
    assert history[0]["evidence"]["registration_job_id"] == task["id"]
    details = client.get(f"{API}/moves/{move['id']}").json()
    assert details["latest_observation"]["task_id"] == result.json()["task_id"]
    remaining = next(i for i in details["items"] if i["verification_status"] == "unverified")
    client.post(f"{API}/moves/{move['id']}/confirmations", json={"idempotency_key": str(uuid.uuid4()),
        "confirmations": [{"move_item_id": remaining["move_item_id"], "result": "not_moved"}]})
    assert client.patch(f"{API}/moves/{move['id']}", json={"status": "completed"}).status_code == 200
    assert client.patch(f"{API}/moves/{move['id']}", json={"status": "in_progress"}).status_code == 409


def test_stale_candidate_and_wrong_target_never_move_items(client):
    old = space(client, "旧家", "home")
    original = item(client, old["id"], name="红色盒子", shape="方形")
    move = create_move(client, old["id"])
    photo = upload(client)
    task = candidate(client, job(client, [photo]), photo)
    route = f"{API}/moves/{move['id']}/observations"
    assert client.post(route, json={"registration_job_id": task["id"], "expected_job_version": 0}).status_code == 409
    result = client.post(route, json={"registration_job_id": task["id"], "expected_job_version": task["version"]}).json()
    match = result["matches"][0]
    body = {"idempotency_key": str(uuid.uuid4()), "confirmations": [{"move_item_id": match["move_item_id"],
        "result": "found", "new_space_id": old["id"], "expected_version": 0}]}
    rejected = client.post(f"{API}/moves/{move['id']}/confirmations", json=body).json()
    assert rejected["rejected"][0]["reason"] == "TARGET_OUTSIDE_MOVE"
    client.patch(f"{API}/items/{original['id']}", json={"expected_version": 0, "quantity": 3})
    body["idempotency_key"] = str(uuid.uuid4())
    body["confirmations"][0]["new_space_id"] = move["target_space_id"]
    conflict = client.post(f"{API}/moves/{move['id']}/confirmations", json=body).json()
    assert conflict["conflicts"][0]["current_version"] == 1
    assert client.get(f"{API}/items/{original['id']}").json()["current_space_id"] == old["id"]


def test_status_and_source_validation(client):
    old = space(client, "旧家", "home")
    child = space(client, "旧家房间", "room", old["id"])
    invalid = client.post(f"{API}/moves", json={"name": "错误", "source_space_id": old["id"], "target_space_id": child["id"]})
    assert invalid.status_code == 400
    move = create_move(client, old["id"])
    assert client.patch(f"{API}/moves/{move['id']}", json={"status": "unknown"}).status_code == 400
    assert client.patch(f"{API}/moves/{move['id']}", json={"status": "cancelled"}).status_code == 200
    assert client.post(f"{API}/moves/{move['id']}/observations", json={}).status_code == 409
