"""Follow-up endpoint: plain text only, owner-only sending, validated recipients."""

import uuid

import pytest

from app.services.processing import process_meeting
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def test_draft_is_plain_text(api, two_users, auth_header) -> None:
    a, b = two_users
    h = auth_header(a)
    mid = await create(api, h, title='Plan <img src=x onerror="alert(1)">')
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))

    res = await api.post(f"/api/meetings/{mid}/follow-up", json={}, headers=h)
    assert res.status_code == 200, res.text
    data = res.json()
    assert set(data) == {"subject", "body_text", "recipients", "sent"}  # no HTML for the app
    assert data["subject"].startswith("[Follow-up] Plan <img")
    assert f"/meetings/{mid}" in data["body_text"]
    assert data["sent"] is False
    # Another user can't draft it either.
    other = await api.post(f"/api/meetings/{mid}/follow-up", json={}, headers=auth_header(b))
    assert other.status_code == 404


async def test_recipients_are_validated(api, two_users, auth_header) -> None:
    a, _ = two_users
    h = auth_header(a)
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    url = f"/api/meetings/{mid}/follow-up"
    bad = await api.post(url, json={"send_email": True, "recipients": ["not-an-email"]}, headers=h)
    assert bad.status_code == 422
    many = [f"p{i}@example.test" for i in range(21)]
    assert (await api.post(url, json={"recipients": many}, headers=h)).status_code == 422


async def test_only_the_owner_can_send(api, two_users, auth_header) -> None:
    from tests.integration.test_workspaces import (
        hdr,
        invite_and_join,
        make_workspace,
        workspace_meeting,
    )

    a, b = two_users
    ha = hdr(auth_header, a)
    ws = await make_workspace(api, ha)
    await invite_and_join(api, ws, ha, b, auth_header)
    mid = await workspace_meeting(api, ha, ws)
    url = f"/api/meetings/{mid}/follow-up"
    hb = hdr(auth_header, b)
    assert (await api.post(url, json={}, headers=hb)).status_code == 200  # members may read
    send = {"send_email": True, "recipients": ["x@example.test"]}
    assert (await api.post(url, json=send, headers=hb)).status_code == 409
