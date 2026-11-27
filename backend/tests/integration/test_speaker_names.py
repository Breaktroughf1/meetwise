"""STT-04 rename speakers (and the meeting title)."""

import uuid

import pytest

from app.services.processing import analyze, process_meeting
from app.services.providers.fake import FakeLLMProvider
from tests.integration.conftest import finish_jobs
from tests.integration.test_meeting_endpoints import create

pytestmark = pytest.mark.asyncio


async def test_rename_speakers_applies_to_transcript_and_analysis(api, two_users, auth_header):
    a, b = two_users
    h = auth_header(a)
    mid = await create(api, h)
    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid))
    url = f"/api/meetings/{mid}"

    res = await api.patch(
        url, json={"speaker_names": {"Ravi": "  Ravi   Kumar ", "Priya": "Priya"}}, headers=h
    )
    assert res.status_code == 200
    assert res.json()["speaker_names"] == {"Ravi": "Ravi Kumar"}  # same-as-label mapping dropped

    segs = (await api.get(f"{url}/transcript", headers=h)).json()["segments"]
    ravi = next(s for s in segs if s["speaker_label"] == "Ravi")
    assert ravi["speaker"] == "Ravi Kumar"
    priya = next(s for s in segs if s["speaker_label"] == "Priya")
    assert priya["speaker"] == "Priya"

    bad = await api.patch(url, json={"speaker_names": {"Nobody": "X"}}, headers=h)
    assert bad.status_code == 422 and bad.json()["error"]["code"] == "E-GEN-03"
    assert (await api.patch(url, json={}, headers=h)).status_code == 422
    assert (
        await api.patch(url, json={"speaker_names": {"Ravi": "x"}}, headers=auth_header(b))
    ).status_code == 404

    renamed = await api.patch(url, json={"title": "  Sprint   review "}, headers=h)
    assert renamed.json()["title"] == "Sprint review"

    await api.post(f"{url}/regenerate", headers=h)
    llm = FakeLLMProvider()

    async def step(meeting_id: uuid.UUID) -> None:
        await analyze(meeting_id, llm=llm)

    await finish_jobs(mid)
    await process_meeting(uuid.UUID(mid), analyze_step=step)
    assert "Ravi Kumar:" in llm.calls[0][1]  # the LLM sees the new name

    cleared = await api.patch(url, json={"speaker_names": {"Ravi": ""}}, headers=h)
    assert cleared.json()["speaker_names"] == {}
