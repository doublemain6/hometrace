import uuid

import pytest
from app.models.core import Household, Space

API = "/api/v1/spaces"


def space(client, name, parent=None, kind="room"):
    response = client.post(API, json={"name": name, "kind": kind, "parent_id": parent})
    assert response.status_code == 201
    return response.json()["id"]


def put(client, parent, child, version=0, **overrides):
    return client.put(f"{API}/{parent}/map", json={"expected_version": version,
        "placements": [{"space_id": child, "x": 25, "y": 50, "icon": "cabinet", **overrides}]})


def test_map_round_trip_and_stale_device_conflict(client):
    room = space(client, "书房")
    cabinet = space(client, "书柜", room, "furniture")
    assert client.get(f"{API}/{room}/map").json() == {"space_id": room, "version": 0, "placements": [], "item_placements": []}
    saved = put(client, room, cabinet).json()
    assert saved["version"] == 1 and saved["placements"][0]["x"] == 25
    assert client.get(f"{API}/{room}/map").json() == saved
    assert put(client, room, cabinet, x=70).status_code == 409
    assert client.get(f"{API}/{room}/map").json() == saved
    assert put(client, room, cabinet, 1, x=70).json()["version"] == 2


def test_map_cannot_include_parent_sibling_or_grandchild(client):
    room = space(client, "书房")
    cabinet = space(client, "柜子", room)
    drawer = space(client, "抽屉", cabinet)
    other = space(client, "卧室")
    for invalid in (room, drawer, other, str(uuid.uuid4())):
        assert put(client, room, invalid).status_code == 400
    assert client.get(f"{API}/{room}/map").json()["version"] == 0


@pytest.mark.parametrize("change", [{"x": -1}, {"y": 101}, {"icon": "https://external.test/a.png"}])
def test_map_validates_coordinates_and_only_bundled_icons(client, change):
    room = space(client, "书房")
    cabinet = space(client, "柜子", room)
    assert put(client, room, cabinet, **change).status_code == 400


def test_map_rejects_duplicates_and_unknown_fields(client):
    room = space(client, "书房")
    cabinet = space(client, "柜子", room)
    placement = {"space_id": cabinet, "x": 1, "y": 1, "icon": "cabinet"}
    assert client.put(f"{API}/{room}/map", json={"expected_version": 0, "placements": [placement, placement]}).status_code == 400
    assert client.put(f"{API}/{room}/map", json={"expected_version": 0, "placements": [], "household_id": str(uuid.uuid4())}).status_code == 400


def test_map_household_isolation_and_auth(client, db):
    other_household = Household(name="其他家庭")
    db.add(other_household); db.flush()
    other_space = Space(name="其他家庭的书房", household_id=other_household.id)
    db.add(other_space); db.commit()
    other_id = str(other_space.id)
    assert client.get(f"{API}/{other_id}/map").status_code == 404
    assert put(client, other_id, other_id).status_code == 404
    room = space(client, "本家庭")
    assert put(client, room, other_id).status_code == 400
    client.headers.pop("Authorization")
    assert client.get(f"{API}/{room}/map").status_code == 401


def test_moved_deleted_children_pruned_and_empty_space_map_cascades(client):
    room = space(client, "书房")
    cabinet = space(client, "柜子", room)
    assert put(client, room, cabinet).status_code == 200
    other = space(client, "卧室")
    assert client.patch(f"{API}/{cabinet}", json={"parent_id": other}).status_code == 200
    assert client.get(f"{API}/{room}/map").json()["placements"] == []
    assert client.delete(f"{API}/{room}").status_code == 204
    assert client.get(f"{API}/{room}/map").status_code == 404
    assert put(client, other, cabinet).status_code == 200
    assert client.delete(f"{API}/{cabinet}").status_code == 204
    assert client.get(f"{API}/{other}/map").json()["placements"] == []
