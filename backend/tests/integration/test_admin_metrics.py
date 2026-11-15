"""M8 analytics dashboard: admins only (404 for everyone else), aggregates only."""

import pytest

from app.core.config import get_settings
from app.services.analytics import track
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


@pytest.fixture
def admin_ids(monkeypatch):
    def set_ids(*ids) -> None:
        monkeypatch.setattr(get_settings(), "admin_user_ids", ",".join(str(i) for i in ids))

    yield set_ids


async def test_metrics_for_admins_only(api, two_users, auth_header, admin_ids) -> None:
    a, b = two_users
    admin_ids(a)
    await track("signed_up", b, provider="email")
    await create(api, auth_header(b))  # meeting_created for b
    await track("export", b, format="pdf")
    await track("processing_failed", None, stage="analyzing", error_code="E-AI-02")
    await api.put("/api/waitlist", json={"plan": "student"}, headers=auth_header(b))

    assert (await api.get("/api/admin/metrics", headers=auth_header(b))).status_code == 404
    assert (await api.get("/api/me", headers=auth_header(b))).json()["is_admin"] is False
    assert (await api.get("/api/me", headers=auth_header(a))).json()["is_admin"] is True

    res = await api.get("/api/admin/metrics", params={"days": 7}, headers=auth_header(a))
    assert res.status_code == 200, res.text
    m = res.json()
    assert m["days"] == 7
    assert m["totals"]["meeting_created"] >= 1 and m["totals"]["export"] >= 1
    assert m["meetings_by_source"].get("pasted_text", 0) >= 1
    assert m["exports_by_format"].get("pdf", 0) >= 1
    assert m["processing"]["failures_by_code"].get("E-AI-02", 0) >= 1
    assert m["activation"]["signed_up"] >= 1 and m["activation"]["created_a_meeting"] >= 1
    assert m["waitlist"].get("student monthly", 0) >= 1
    assert m["weekly"] and {"week", "active_users", "meeting_created"} <= m["weekly"][-1].keys()
    # Aggregates only: no user ids or hashes anywhere in the response.
    assert str(a) not in res.text and str(b) not in res.text
    assert all(len(token) < 64 for token in res.text.replace('"', " ").split())

    assert (
        await api.get("/api/admin/metrics", params={"days": 3}, headers=auth_header(a))
    ).status_code == 422


async def test_no_admins_configured_means_404(api, two_users, auth_header, admin_ids) -> None:
    a, _ = two_users
    admin_ids()
    assert (await api.get("/api/admin/metrics", headers=auth_header(a))).status_code == 404
