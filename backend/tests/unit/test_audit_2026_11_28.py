"""Regression tests for the 2026-11-28 code audit (AUD-01..AUD-04)."""

import contextlib
from datetime import date

import pytest

from app.core.config import Settings
from app.schemas.analysis import MeetingAnalysis
from app.services.analysis_pipeline import check_analysis, chunks_for
from app.services.chunking import OUTPUT_RESERVE_TOKENS, PROMPT_RESERVE_TOKENS, limits_for
from app.services.evidence import verify_evidence
from app.services.prompts import PromptSegment

BASE = {
    "app_env": "test",
    "supabase_url": "http://127.0.0.1:54321",
    "supabase_anon_key": "x",
    "supabase_service_role_key": "x",
    "supabase_jwt_secret": "test-jwt-secret-min-32-chars-long-for-hs256",
    "database_url": "postgresql://t:t@127.0.0.1:5432/t",
}
LOCAL = {"airgapped": True, "llm_provider": "ollama", "stt_provider": "faster-whisper"}


# AUD-01 ------------------------------------------------------------------------------
def test_airgapped_accepts_local_engines() -> None:
    for url in (
        "http://localhost:11434",
        "http://host.docker.internal:11434",
        "http://ollama:11434",
        "http://172.17.0.1:11434",
    ):
        Settings(**BASE, **LOCAL, ollama_base_url=url)
    Settings(**BASE, **LOCAL, email_provider="smtp", smtp_host="mailpit")  # local mail catcher


@pytest.mark.parametrize(
    "override",
    [
        {"llm_provider": "gemini"},
        {"stt_provider": "assemblyai"},
        {"ollama_base_url": "https://ollama.example.com"},
        {"ollama_base_url": "http://8.8.8.8:11434"},
        {"email_provider": "resend"},
        {"email_provider": "smtp", "smtp_host": "smtp.gmail.com"},
        {"sentry_dsn": "https://key@o0.ingest.sentry.io/1"},
    ],
)
def test_airgapped_refuses_anything_that_leaves_the_host(override) -> None:
    with pytest.raises(ValueError, match="AIRGAPPED=true"):
        Settings(**BASE, **{**LOCAL, **override})


# AUD-02 ------------------------------------------------------------------------------
class _SmallContextLLM:
    name, model, context_tokens = "fake", "fake", 16_384


def test_chunk_limits_fit_the_ollama_context() -> None:
    threshold, size = limits_for(16_384)
    assert threshold + PROMPT_RESERVE_TOKENS + OUTPUT_RESERVE_TOKENS <= 16_384 and size <= threshold
    assert limits_for(None) == (25_000, 12_000)


def test_a_20k_token_meeting_is_chunked_for_a_16k_model() -> None:
    seg = "word " * 80  # ~100 tokens per segment with the line overhead
    segments = [PromptSegment(i, i * 5, "Ravi", seg) for i in range(200)]  # ~20k tokens
    assert len(chunks_for(segments, _SmallContextLLM())) > 1


# AUD-03 ------------------------------------------------------------------------------
SEGMENTS = ["Maybe we could ship on Friday, but I'm not sure yet.", "Yes.", "Sure."]


def test_one_word_quote_is_not_verified() -> None:
    r = verify_evidence("Yes.", SEGMENTS, 1)
    assert r.verified is False and r.segment_idx == 1 and r.score == 100


def test_four_word_quote_still_verifies() -> None:
    assert verify_evidence("we could ship on Friday", SEGMENTS, 0).verified is True


# AUD-04 ------------------------------------------------------------------------------
def _segments() -> list[PromptSegment]:
    return [
        PromptSegment(0, 0, "Ravi", "Okay, the team will look into the pricing page next."),
        PromptSegment(1, 5, "Anita", "I will ask Priya to send the invoice to the client."),
    ]


@pytest.mark.parametrize(
    ("owner", "flagged"),
    [
        ("Ravi", False),
        ("Anita", False),
        ("Priya", False),
        ("the team", True),
        ("the pricing page", True),
        ("client", True),
    ],
)
def test_owner_must_be_a_name(owner: str, flagged: bool) -> None:
    analysis = MeetingAnalysis.model_validate(
        {
            "overview": "x",
            "key_points": [],
            "decisions": [],
            "open_questions": [],
            "action_items": [
                {
                    "task": "Look into the pricing page",
                    "owner": owner,
                    "due_date": None,
                    "due_date_text": "tomorrow",
                    "evidence": "the team will look into the pricing page next",
                    "segment_idx": 0,
                    "confidence": "high",
                    "needs_review": False,
                }
            ],
        }
    )
    _, items = check_analysis(
        analysis,
        segments=_segments(),
        participants=["Ravi", "Anita"],
        meeting_date=date(2026, 11, 27),
    )
    assert items[0].needs_review is flagged


def test_largest_prompt_fits_the_reserve() -> None:
    """The prompt reserve covers rules + a maximum custom template + long title and names."""
    from app.services.chunking import CHARS_PER_TOKEN
    from app.services.prompts import build_messages, load_prompt

    system, user = build_messages(
        load_prompt(),
        title="T" * 200,
        meeting_date=date(2026, 11, 28),
        participants=["Participant Name"] * 30,
        segments=[],
        part_note="(part 3 of 4)",
        custom_template_name="x" * 80,
        custom_template_instructions="y" * 4000,
    )
    assert (len(system) + len(user)) // CHARS_PER_TOKEN < PROMPT_RESERVE_TOKENS


async def test_ollama_reply_is_capped_to_the_output_reserve() -> None:
    import httpx

    from app.services.providers.ollama import OllamaProvider

    sent = {}

    def handler(req: httpx.Request) -> httpx.Response:
        import json

        sent.update(json.loads(req.content))
        return httpx.Response(200, json={"message": {"content": "{}"}, "prompt_eval_count": 1})

    llm = OllamaProvider(client=httpx.AsyncClient(transport=httpx.MockTransport(handler)))
    with contextlib.suppress(Exception):  # the empty reply may fail; only the request matters
        await llm.generate_json("s", "u", MeetingAnalysis)
    assert sent["options"]["num_predict"] == OUTPUT_RESERVE_TOKENS
    assert sent["options"]["num_ctx"] == 16_384


def test_check_analysis_takes_the_evidence_threshold() -> None:
    """EVAL: the sweep re-checks the same model output at other thresholds."""
    analysis = MeetingAnalysis.model_validate(
        {
            "overview": "x",
            "key_points": [],
            "decisions": [
                {
                    "decision": "Look at pricing",
                    "evidence": "the team will look into pricing next",  # drops one word
                    "segment_idx": 0,
                }
            ],
            "open_questions": [],
            "action_items": [],
        }
    )
    kw = {"segments": _segments(), "participants": ["Ravi"], "meeting_date": date(2026, 11, 27)}
    loose, _ = check_analysis(analysis, **kw, evidence_threshold=60)
    strict, _ = check_analysis(analysis, **kw, evidence_threshold=100)
    assert loose[0].needs_review is False and strict[0].needs_review is True


@pytest.mark.parametrize("raw", ["0000-01-01", "0001-01-01", "not a date", "2026-13-40", ""])
def test_placeholder_or_impossible_due_date_becomes_none(raw) -> None:
    """A model wrote due_date "0000-01-01" for "no date" and the whole analysis failed. Such a
    value is no date at all: it becomes None (the item still goes to review in check_analysis)."""
    item = {
        "task": "Send the slides",
        "owner": None,
        "due_date": raw,
        "due_date_text": None,
        "evidence": "I will send the slides",
        "segment_idx": 0,
        "confidence": "high",
        "needs_review": False,
    }
    a = MeetingAnalysis.model_validate(
        {
            "overview": "x",
            "key_points": [],
            "decisions": [],
            "open_questions": [],
            "action_items": [item],
        }
    )
    assert a.action_items[0].due_date is None


def test_real_due_dates_are_kept() -> None:
    item = {
        "task": "Send the slides",
        "owner": "Ravi",
        "due_date": "2026-12-04",
        "due_date_text": "on 4 December",
        "evidence": "I will send the slides on 4 December",
        "segment_idx": 0,
        "confidence": "high",
        "needs_review": False,
    }
    a = MeetingAnalysis.model_validate(
        {
            "overview": "x",
            "key_points": [],
            "decisions": [],
            "open_questions": [],
            "action_items": [item],
        }
    )
    from datetime import date as d

    assert a.action_items[0].due_date == d(2026, 12, 4)
