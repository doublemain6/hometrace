import uuid
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.constants import DEMO_HOUSEHOLD_ID
from app.models.core import Household, Item, PositionHistory, Space
from app.models.search_move import ItemEmbedding
from app.schemas.inventory import ItemPatch
from app.services.item_service import update_item

API = "/api/v1"


def space(client, name="书房", kind="room", parent_id=None):
    response = client.post(f"{API}/spaces", json={"name": name, "kind": kind, "parent_id": parent_id})
    assert response.status_code == 201, response.text
    return response.json()


def item(client, space_id=None, **overrides):
    body = {"idempotency_key": str(uuid.uuid4()), "name": "红色圆形盒子", "colors": ["红色"],
            "shape": "圆形", "current_space_id": space_id, **overrides}
    response = client.post(f"{API}/items", json=body)
    assert response.status_code == 201, response.text
    return response.json()


def test_registration_search_and_space_tree(client, db):
    home = space(client, "旧家", "home")
    room = space(client, parent_id=home["id"])
    desk = space(client, "书桌", "furniture", room["id"])
    drawer = space(client, "左侧抽屉", "drawer", desk["id"])
    created = item(client, drawer["id"])
    assert created["colors"] == ["red"]
    assert created["location_path"] == "测试家庭 / 旧家 / 书房 / 书桌 / 左侧抽屉"
    result = client.post(f"{API}/search", json={"colors": ["red"], "shape": "圆形"}).json()
    assert result["total"] == 1
    assert result["results"][0]["item_id"] == created["id"]
    assert result["results"][0]["space_id"] == drawer["id"]
    assert db.get(ItemEmbedding, uuid.UUID(created["id"])) is not None
    tree = client.get(f"{API}/spaces/tree").json()
    assert tree[0]["children"][0]["children"][0]["children"][0]["children"][0]["item_count"] == 1


def test_item_creation_is_idempotent(client):
    body = {"idempotency_key": str(uuid.uuid4()), "name": "胶带"}
    first = client.post(f"{API}/items", json=body)
    again = client.post(f"{API}/items", json=body)
    assert first.status_code == again.status_code == 201
    assert first.json() == again.json()
    assert client.get(f"{API}/items").json()["total"] == 1
    changed = client.post(f"{API}/items", json={**body, "name": "剪刀"})
    assert changed.status_code == 409


def test_patch_checks_version_and_updates_index(client, db):
    created = item(client)
    response = client.patch(f"{API}/items/{created['id']}", json={
        "expected_version": 0, "name": "蓝色盒子", "colors": ["蓝色"], "quantity": 2})
    assert response.status_code == 200
    assert response.json()["version"] == 1
    assert response.json()["colors"] == ["blue"]
    stale = client.patch(f"{API}/items/{created['id']}", json={"expected_version": 0, "quantity": 99})
    assert stale.status_code == 409
    assert stale.json()["error"]["details"]["current_version"] == 1
    assert client.get(f"{API}/items/{created['id']}").json()["quantity"] == 2
    assert "蓝色盒子" in db.get(ItemEmbedding, uuid.UUID(created["id"])).embedding_text


def test_space_rename_reindexes_descendants_and_keeps_history(client, db):
    room = space(client)
    desk = space(client, "书桌", "furniture", room["id"])
    created = item(client, desk["id"])
    assert client.patch(f"{API}/spaces/{room['id']}", json={"name": "新书房"}).status_code == 200
    assert "新书房" in db.get(ItemEmbedding, uuid.UUID(created["id"])).embedding_text
    old_history = client.get(f"{API}/items/{created['id']}/history").json()
    assert old_history[0]["to_path"] == "测试家庭 / 书房 / 书桌"


def test_space_cycle_and_nonempty_delete_rejected(client):
    room = space(client)
    desk = space(client, "书桌", "furniture", room["id"])
    assert client.patch(f"{API}/spaces/{room['id']}", json={"parent_id": desk["id"]}).status_code == 409
    assert client.patch(f"{API}/spaces/{room['id']}", json={"parent_id": room["id"]}).status_code == 409
    assert client.delete(f"{API}/spaces/{room['id']}").status_code == 409
    item(client, desk["id"])
    assert client.delete(f"{API}/spaces/{desk['id']}").status_code == 409
    empty = space(client, "空箱子", "container")
    assert client.delete(f"{API}/spaces/{empty['id']}").status_code == 204


def test_move_has_history_and_idempotent_receipt(client):
    old = space(client, "旧位置")
    new = space(client, "新位置")
    created = item(client, old["id"])
    body = {"idempotency_key": str(uuid.uuid4()), "expected_version": 0,
            "new_space_id": new["id"], "evidence": {"source": "manual"}}
    first = client.post(f"{API}/items/{created['id']}/move", json=body)
    again = client.post(f"{API}/items/{created['id']}/move", json=body)
    assert first.status_code == again.status_code == 200
    assert first.json() == again.json()
    history = client.get(f"{API}/items/{created['id']}/history").json()
    assert len(history) == 2
    assert history[0]["from_path"] == "测试家庭 / 旧位置"
    assert history[0]["to_path"] == "测试家庭 / 新位置"
    assert history[0]["evidence"] == {"source": "manual"}


def test_moving_confirmation_integrates_with_a_and_replays(client):
    old = space(client, "旧家", "home")
    new = space(client, "新家", "home")
    created = item(client, old["id"])
    move = client.post(f"{API}/moves", json={"name": "第一次搬家"}).json()
    details = client.get(f"{API}/moves/{move['id']}").json()
    body = {"idempotency_key": str(uuid.uuid4()), "confirmations": [{
        "move_item_id": details["items"][0]["move_item_id"], "item_id": created["id"],
        "result": "found", "new_space_id": new["id"], "expected_version": 0,
        "evidence": {"source": "moving_manual"}}]}
    first = client.post(f"{API}/moves/{move['id']}/confirmations", json=body)
    assert first.status_code == 200, first.text
    assert first.json()["confirmed"][0]["new_version"] == 1
    assert client.post(f"{API}/moves/{move['id']}/confirmations", json=body).json() == first.json()
    current = client.get(f"{API}/items/{created['id']}").json()
    assert current["current_space_id"] == new["id"]
    assert current["version"] == 1
    history = client.get(f"{API}/items/{created['id']}/history").json()
    assert len(history) == 2
    assert history[0]["evidence"]["source"] == "moving_manual"
    snapshot = client.get(f"{API}/moves/{move['id']}").json()["items"][0]["snapshot"]
    assert snapshot["old_space_id"] == old["id"]


def test_not_found_stays_unverified(client):
    item(client)
    move = client.post(f"{API}/moves", json={"name": "核验"}).json()
    entry = client.get(f"{API}/moves/{move['id']}").json()["items"][0]
    body = {"idempotency_key": str(uuid.uuid4()), "confirmations": [{
        "move_item_id": entry["move_item_id"], "result": "not_found"}]}
    assert client.post(f"{API}/moves/{move['id']}/confirmations", json=body).status_code == 200
    assert client.get(f"{API}/moves/{move['id']}").json()["summary"]["unverified"] == 1


def test_delete_removes_search_index_and_refuses_snapshot_reference(client, db):
    created = item(client)
    assert client.delete(f"{API}/items/{created['id']}?expected_version=0").status_code == 204
    assert db.get(ItemEmbedding, uuid.UUID(created["id"])) is None
    assert client.post(f"{API}/search", json={"name": "盒子"}).json()["total"] == 0
    second = item(client)
    client.post(f"{API}/moves", json={"name": "保护快照"})
    assert client.delete(f"{API}/items/{second['id']}?expected_version=0").status_code == 409


def test_household_boundary_for_items_and_spaces(client, db):
    foreign_home = Household(id=uuid.uuid4(), name="另一家庭")
    db.add(foreign_home)
    db.flush()
    foreign_space = Space(id=uuid.uuid4(), household_id=foreign_home.id, name="私有空间", kind="room")
    db.add(foreign_space)
    db.flush()
    foreign_item = Item(id=uuid.uuid4(), household_id=foreign_home.id, name="私有物品", current_space_id=foreign_space.id)
    db.add(foreign_item)
    db.commit()
    assert client.get(f"{API}/spaces/{foreign_space.id}").status_code == 404
    assert client.get(f"{API}/items/{foreign_item.id}").status_code == 404
    assert client.get(f"{API}/items").json()["total"] == 0
    assert client.post(f"{API}/spaces", json={"name": "越界", "parent_id": str(foreign_space.id)}).status_code == 404
    created = item(client)
    response = client.post(f"{API}/items/{created['id']}/move", json={
        "idempotency_key": str(uuid.uuid4()), "expected_version": 0, "new_space_id": str(foreign_space.id)})
    assert response.status_code == 404
    assert client.get(f"{API}/items/{created['id']}").json()["version"] == 0


@pytest.mark.parametrize("changes", [{"name": " "}, {"quantity": 0}, {"quantity": True},
                                   {"name": None}, {"colors": None}, {"colors": [""]},
                                   {"tags": [" "]}, {"household_id": str(uuid.uuid4())}])
def test_invalid_item_changes_have_contract_error(client, changes):
    created = item(client)
    response = client.patch(f"{API}/items/{created['id']}", json={"expected_version": 0, **changes})
    assert response.status_code == 400
    assert response.json()["error"]["code"] == "INVALID_REQUEST"


def test_auth_required_and_unknown_space(client):
    assert client.get(f"{API}/items", headers={"Authorization": "Bearer wrong"}).status_code == 401
    response = client.post(f"{API}/items", json={"idempotency_key": str(uuid.uuid4()), "name": "测试",
                                               "current_space_id": str(uuid.uuid4())})
    assert response.status_code == 404


def test_two_concurrent_updates_cannot_both_use_same_version(test_engine):
    household_id, item_id = uuid.uuid4(), uuid.uuid4()
    with Session(test_engine) as db:
        db.add(Household(id=household_id, name="并发测试"))
        db.flush()
        db.add(Item(id=item_id, household_id=household_id, name="原始名称"))
        db.commit()

    def edit(name):
        with Session(test_engine, expire_on_commit=False, autoflush=False) as db:
            try:
                update_item(db, household_id, uuid.uuid4(), item_id, ItemPatch(expected_version=0, name=name))
                return 200
            except HTTPException as error:
                db.rollback()
                return error.status_code

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(edit, ["修改一", "修改二"]))
    assert sorted(results) == [200, 409]
    with Session(test_engine) as db:
        assert db.get(Item, item_id).version == 1


def test_failed_index_update_rolls_back_inventory(client, db, monkeypatch):
    from app.services import item_service

    def fail_embedding(*args):
        raise HTTPException(status_code=503, detail={"code": "AI_UNAVAILABLE", "message": "测试故障"})

    monkeypatch.setattr(item_service, "reindex", fail_embedding)
    response = client.post(f"{API}/items", json={"idempotency_key": str(uuid.uuid4()), "name": "不应保存"})
    assert response.status_code == 503
    assert db.scalar(select(func.count()).select_from(Item).where(Item.household_id == DEMO_HOUSEHOLD_ID)) == 0
    assert db.scalar(select(func.count()).select_from(PositionHistory)
                     .where(PositionHistory.household_id == DEMO_HOUSEHOLD_ID)) == 0
