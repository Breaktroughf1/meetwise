"""AUTH-06: a Google (OAuth) sign-up has no profile until the Welcome step."""

import uuid

import pytest
from sqlalchemy import text

from tests.integration.conftest import admin_session, delete_user

pytestmark = pytest.mark.asyncio


async def create_oauth_user() -> uuid.UUID:
    uid = uuid.uuid4()
    async with admin_session() as s:
        await s.execute(
            text(
                "insert into auth.users (id, instance_id, aud, role, email, raw_user_meta_data,"
                " raw_app_meta_data, created_at, updated_at) values (:id,"
                " '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',"
                ' :email, \'{"full_name": "G User"}\', \'{"provider": "google"}\', now(), now())'
            ),
            {"id": uid, "email": f"{uid}@example.test"},
        )
    return uid


async def test_google_signup_must_confirm_before_using_the_app(api, auth_header) -> None:
    uid = await create_oauth_user()
    try:
        h = auth_header(uid)
        res = await api.get("/api/meetings", headers=h)
        assert res.status_code == 403 and res.json()["error"]["code"] == "E-AUTH-09"

        bad = await api.post(
            "/api/me/onboarding",
            json={"adult_confirmed": False, "privacy_notice_version": "v0.1"},
            headers=h,
        )
        assert bad.status_code == 422
        ok = await api.post(
            "/api/me/onboarding",
            json={"adult_confirmed": True, "privacy_notice_version": "v0.1"},
            headers=h,
        )
        assert ok.status_code == 204
        assert (await api.get("/api/meetings", headers=h)).status_code == 200
        again = await api.post(
            "/api/me/onboarding",
            json={"adult_confirmed": True, "privacy_notice_version": "v9"},
            headers=h,
        )
        assert again.status_code == 204  # idempotent; the existing profile is not changed
        async with admin_session() as s:
            version = await s.scalar(
                text("select privacy_notice_version from profiles where id = :id"), {"id": uid}
            )
        assert version == "v0.1"
    finally:
        await delete_user(uid)


async def test_email_signup_without_confirmation_is_still_rejected() -> None:
    uid = uuid.uuid4()
    with pytest.raises(Exception, match="18 or older"):
        async with admin_session() as s:
            await s.execute(
                text(
                    "insert into auth.users (id, instance_id, aud, role, email, raw_user_meta_data,"
                    " raw_app_meta_data, created_at, updated_at) values (:id,"
                    " '00000000-0000-0000-0000-000000000000', 'authenticated', 'authenticated',"
                    " :email, '{}', '{\"provider\": \"email\"}', now(), now())"
                ),
                {"id": uid, "email": f"{uid}@example.test"},
            )


async def test_deleted_account_still_gets_session_expired(api, auth_header) -> None:
    res = await api.get("/api/meetings", headers=auth_header(uuid.uuid4()))
    assert res.status_code == 401 and res.json()["error"]["code"] == "E-AUTH-04"
    res = await api.post(
        "/api/me/onboarding",
        json={"adult_confirmed": True, "privacy_notice_version": "v0.1"},
        headers=auth_header(uuid.uuid4()),
    )
    assert res.status_code == 401
