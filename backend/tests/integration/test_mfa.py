"""RR-5: once a user has a verified TOTP factor, the API only accepts aal2 tokens (E-AUTH-05)."""

import uuid

from sqlalchemy import text

from tests.integration.conftest import admin_session


async def add_factor(user_id: uuid.UUID, status: str = "verified") -> None:
    async with admin_session() as s:
        await s.execute(
            text(
                "insert into auth.mfa_factors (id, user_id, friendly_name, factor_type, status,"
                " created_at, updated_at, secret) values (:id, :uid, :name, 'totp', cast(:st as"
                " auth.factor_status), now(), now(), 'test-secret')"
            ),
            {"id": uuid.uuid4(), "uid": user_id, "name": f"phone-{uuid.uuid4()}", "st": status},
        )


async def test_without_a_factor_aal1_is_enough(api, two_users, auth_header) -> None:
    a, _ = two_users
    assert (await api.get("/api/me", headers=auth_header(a, aal="aal1"))).status_code == 200


async def test_verified_factor_requires_aal2(api, two_users, auth_header) -> None:
    a, b = two_users
    await add_factor(a)
    res = await api.get("/api/me", headers=auth_header(a, aal="aal1"))
    assert res.status_code == 403
    assert res.json()["error"]["code"] == "E-AUTH-05"
    # Tokens without an aal claim are treated as aal1.
    assert (await api.get("/api/meetings", headers=auth_header(a))).status_code == 403
    assert (await api.get("/api/me", headers=auth_header(a, aal="aal2"))).status_code == 200
    # Another user's factor changes nothing for B.
    assert (await api.get("/api/me", headers=auth_header(b, aal="aal1"))).status_code == 200


async def test_unverified_factor_does_not_lock_the_user_out(api, two_users, auth_header) -> None:
    a, _ = two_users
    await add_factor(a, status="unverified")  # enrollment started, code never confirmed
    assert (await api.get("/api/me", headers=auth_header(a, aal="aal1"))).status_code == 200


async def test_assurance_function_is_not_callable_by_browser_roles() -> None:
    async with admin_session() as s:
        rows = (
            await s.execute(
                text(
                    "select r, has_function_privilege(r, 'public.current_user_requires_aal2()',"
                    " 'execute') from unnest(array['anon','authenticated','meetwise_api']) r"
                )
            )
        ).all()
    assert dict(rows) == {"anon": False, "authenticated": False, "meetwise_api": True}
