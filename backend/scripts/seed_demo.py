"""Pre-process the demo meeting for an existing account (demo task D-15, backup plan).

    cd backend && uv run python -m scripts.seed_demo --email you@example.com --date 2026-11-14

Uses the providers configured in backend/.env (fake = offline demo notes; gemini = real call).
Creates a pasted-text meeting from fixtures/transcripts/demo-sprint-planning.txt and runs the
same processing pipeline as the app. Prints only IDs and the final status (no content).
"""

import argparse
import asyncio
import uuid
from datetime import UTC, date, datetime

from sqlalchemy import insert, select, text

from app.core.db import get_engine, service_session
from app.core.logging import configure_logging
from app.models import Meeting, TranscriptSegment
from app.services.processing import process_meeting
from app.services.providers.fake import DEMO_TRANSCRIPT
from app.services.transcript_text import parse_transcript_text

TITLE = "Capstone sprint planning (backup)"
PARTICIPANTS = ["Priya", "Ravi", "Anita"]


async def seed(email: str, meeting_date: date) -> None:
    async with service_session() as s:
        user_id = (
            await s.execute(text("select public.user_id_by_email(:e)"), {"e": email})
        ).scalar_one_or_none()
    if user_id is None:
        raise SystemExit("No account with that email. Sign up in the app first.")

    meeting_id = uuid.uuid4()
    spoken = [seg for seg in parse_transcript_text(DEMO_TRANSCRIPT.read_text()) if seg.speaker]
    async with service_session() as s:
        await s.execute(
            insert(Meeting).values(
                id=meeting_id,
                user_id=user_id,
                title=TITLE,
                meeting_date=meeting_date,
                participants=PARTICIPANTS,
                source_type="pasted_text",
                status="uploaded",
                consent_confirmed_at=datetime.now(UTC),
            )
        )
        for i, seg in enumerate(spoken):
            s.add(
                TranscriptSegment(
                    meeting_id=meeting_id,
                    idx=i,
                    start_ms=i * 8000,
                    speaker=seg.speaker,
                    text=seg.text,
                    original_text=seg.text,
                )
            )

    configure_logging()  # failure details (metadata only) appear as JSON lines
    await process_meeting(meeting_id)
    async with service_session() as s:
        status, code = (
            await s.execute(
                select(Meeting.status, Meeting.error_code).where(Meeting.id == meeting_id)
            )
        ).one()
    await get_engine().dispose()
    print(f"meeting {meeting_id}: {status}" + (f" ({code})" if code else ""))


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--email", required=True)
    ap.add_argument("--date", type=date.fromisoformat, default=date.today())
    args = ap.parse_args()
    asyncio.run(seed(args.email, args.date))


if __name__ == "__main__":
    main()
