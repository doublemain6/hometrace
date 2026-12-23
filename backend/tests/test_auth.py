import uuid
from datetime import datetime, timedelta, timezone

import jwt
import pytest
from sqlalchemy import func, select

from app.config import settings
from app.models.auth import Account, AuthSession
from app.models.core import Household
from app.services.auth_service import AUDIENCE, ISSUER, passwords, signing_key

API = "/api/v1"
PASSWORD = "Test-only-password-2026"


def register(client, username="new_owner"):
    response = client.post(f"{API}/auth/register", json={
        "username": username, "password": PASSWORD, "household_name": "新家庭", "display_name": "小林"})
    assert response.status_code == 201, response.text
    return response.json()


def headers(token):
    return {"Authorization": "Bearer " + token}


def test_register_login_me_and_logout(client, db):
    registered = register(client)
    profile = registered["user"]
    assert profile["is_owner"] is True
    assert profile["display_name"] == "小林"
    assert profile["household_name"] == "新家庭"
    account = db.get(Account, uuid.UUID(profile["account_id"]))
    assert account.password_hash != PASSWORD
    assert passwords.verify(PASSWORD, account.password_hash)
    token = registered["access_token"]
    assert client.get(f"{API}/auth/me", headers=headers(token)).json() == profile
    homes = client.get(f"{API}/spaces/tree", headers=headers(token)).json()
    assert len(homes) == 1 and homes[0]["kind"] == "home"
    assert client.get(f"{API}/items", headers=headers(token)).json()["total"] == 0
    logged_in = client.post(f"{API}/auth/login", json={"username": "NEW_OWNER", "password": PASSWORD})
    assert logged_in.status_code == 200
    assert logged_in.json()["user"] == profile
    assert client.post(f"{API}/auth/logout", headers=headers(token)).status_code == 204
    assert client.get(f"{API}/auth/me", headers=headers(token)).status_code == 401
    assert client.get(f"{API}/auth/me", headers=headers(logged_in.json()["access_token"])).status_code == 200


def test_duplicate_username_does_not_create_another_household(client, db):
    register(client)
    count = db.scalar(select(func.count()).select_from(Household))
    response = client.post(f"{API}/auth/register", json={"username": "NEW_OWNER", "password": PASSWORD})
    assert response.status_code == 409
    assert db.scalar(select(func.count()).select_from(Household)) == count


@pytest.mark.parametrize("body", [
    {"username": "x", "password": PASSWORD},
    {"username": "invalid name", "password": PASSWORD},
    {"username": "new_owner", "password": "short"},
    {"username": "new_owner", "password": PASSWORD, "household_name": " "},
    {"username": "new_owner", "password": PASSWORD, "household_id": str(uuid.uuid4())},
])
def test_registration_validation(client, body):
    assert client.post(f"{API}/auth/register", json=body).status_code == 400


def test_login_errors_do_not_disclose_account_existence(client):
    register(client)
    errors = []
    for username in ("new_owner", "unknown_user"):
        response = client.post(f"{API}/auth/login", json={"username": username, "password": "Wrong-password-2026"})
        assert response.status_code == 401
        errors.append(response.json())
    assert errors[0] == errors[1]


def test_old_dev_token_rejected_unless_explicitly_enabled(client, monkeypatch):
    assert client.get(f"{API}/auth/me", headers=headers("dev-token-123")).status_code == 401
    monkeypatch.setattr(settings, "allow_dev_token", True)
    response = client.get(f"{API}/auth/me", headers=headers("dev-token-123"))
    assert response.status_code == 200
    assert response.json()["auth_mode"] == "dev"


def test_expired_and_revoked_sessions_rejected(client, db):
    registered = register(client)
    token = registered["access_token"]
    claims = jwt.decode(token, signing_key(), algorithms=["HS256"], issuer=ISSUER, audience=AUDIENCE)
    expired = jwt.encode({**claims, "exp": datetime.now(timezone.utc) - timedelta(seconds=5)}, signing_key(), algorithm="HS256")
    assert client.get(f"{API}/auth/me", headers=headers(expired)).status_code == 401
    session = db.get(AuthSession, uuid.UUID(claims["jti"]))
    session.expires_at = datetime.now(timezone.utc) - timedelta(seconds=5)
    db.commit()
    assert client.get(f"{API}/auth/me", headers=headers(token)).status_code == 401


def test_disabled_account_rejected(client, db):
    registered = register(client)
    account = db.get(Account, uuid.UUID(registered["user"]["account_id"]))
    account.is_active = False
    db.commit()
    assert client.get(f"{API}/items", headers=headers(registered["access_token"])).status_code == 401
    assert client.post(f"{API}/auth/login", json={"username": "new_owner", "password": PASSWORD}).status_code == 401


def test_real_accounts_are_isolated_in_inventory_search_and_suggestions(client):
    alice, bob = register(client, "alice_owner"), register(client, "bob_owner")
    a, b = headers(alice["access_token"]), headers(bob["access_token"])
    a_home = client.get(f"{API}/spaces/tree", headers=a).json()[0]
    created = client.post(f"{API}/items", headers=a, json={
        "idempotency_key": str(uuid.uuid4()), "name": "订书机", "category": "文具", "current_space_id": a_home["id"]}).json()
    assert client.get(f"{API}/items/{created['id']}", headers=b).status_code == 404
    assert client.get(f"{API}/spaces/{a_home['id']}", headers=b).status_code == 404
    assert client.post(f"{API}/search", headers=b, json={"name": "订书机"}).json()["total"] == 0
    suggestion = client.post(f"{API}/location-suggestions", headers=a, json={"q": "订书机"})
    assert suggestion.status_code == 200, suggestion.text
    assert suggestion.json()["candidates"][0]["space_id"] == a_home["id"]
    sid = suggestion.json()["suggestion_id"]
    assert client.patch(f"{API}/location-suggestions/{sid}/feedback", headers=b, json={"result": "found"}).status_code == 404
    assert client.post(f"{API}/location-suggestions", headers=b,
                       json={"q": "订书机", "item_id": created["id"]}).status_code == 404
    assert client.patch(f"{API}/location-suggestions/{sid}/feedback", headers=a, json={"result": "found"}).status_code == 200
