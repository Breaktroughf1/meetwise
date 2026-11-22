"""Meetings API (docs/08 §4). Demo: multipart create for audio, TXT and pasted text (DD-02)."""

import contextlib
import logging
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Literal
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, File, Form, Query, Request, Response, UploadFile
from sqlalchemy import delete, func, insert, or_, select, update
from sqlalchemy import text as sql_text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import limits
from app.core.config import Settings, get_settings
from app.core.db import get_user_session, service_session
from app.core.errors import AppError, message_for, not_found
from app.core.limits import rate_limit
from app.core.security import CurrentUser, get_current_user
from app.models import (
    ActionItem,
    Analysis,
    Decision,
    DeletionLog,
    Meeting,
    TranscriptSegment,
    Workspace,
    WorkspaceMember,
)
from app.schemas.meetings import (
    ActionItemOut,
    AnalysisOut,
    DecisionOut,
    FollowUpEmailRequest,
    FollowUpEmailResponse,
    MeetingCreated,
    MeetingDetail,
    MeetingList,
    MeetingPatch,
    MeetingStatus,
    MeetingSummary,
    SegmentOut,
    TaskExportItem,
    TaskExportRequest,
    TaskExportResponse,
    Transcript,
    TranscriptPatch,
    UploadRequest,
    UploadTicket,
)
from app.services import jobs
from app.services.analytics import duration_bucket, track
from app.services.document_parser import parse_transcript_file
from app.services.email import enabled as email_enabled, send_email
from app.services.evidence import verify_evidence
from app.services.export_chat import render_chat
from app.services.export_md import ExportDecision, ExportMeeting, ExportTask, render_markdown
from app.services.export_pdf import pdf_filename, render_pdf
from app.services.file_validation import (
    MB,
    TRANSCRIPT_MAX_MB,
    check_audio_duration,
    check_audio_upload,
    check_video_upload,
    validate_audio,
    validate_text,
    validate_video,
)
from app.services.malware_scan import ScanUnavailable, scan_bytes
from app.services.processing import RUNNING
from app.services.storage import (
    UPLOAD_URL_TTL_S,
    Storage,
    StorageError,
    get_storage,
    owned_path,
)
from app.services.stt_hints import MAX_HINTS, clean_hint
from app.services.transcript_text import parse_transcript_text
from app.services.usage import check_audio_cap

router = APIRouter(prefix="/meetings", tags=["meetings"])
log = logging.getLogger("meetwise.api.meetings")
IST = ZoneInfo("Asia/Kolkata")
MEDIA_CONTENT_TYPE = {
    "mp3": "audio/mpeg",
    "wav": "audio/wav",
    "m4a": "audio/mp4",
    "webm": "video/webm",
    "mp4": "video/mp4",
    "mov": "video/quicktime",
    "mkv": "video/x-matroska",
}
AUDIO_CONTENT_TYPE = MEDIA_CONTENT_TYPE


def today_ist() -> date:
    return datetime.now(IST).date()


def _clean_terms(raw: list[str]) -> list[str]:
    """STT-05 names and terms (FSD S-04): strict, so the user learns about entries that would
    otherwise be dropped from the transcription hints."""
    terms: list[str] = []
    for entry in raw:
        if not entry.strip():
            continue
        text = clean_hint(entry)
        if text is None:
            raise AppError("E-GEN-03", 422, fields=["terms"])
        if text.casefold() not in {t.casefold() for t in terms}:
            terms.append(text)
    if len(terms) > MAX_HINTS:
        raise AppError("E-GEN-03", 422, fields=["terms"])
    return terms


def _check_details(
    title: str, meeting_date: date, consent: bool, participants: list[str]
) -> tuple[str, list[str]]:
    """Checks shared by every way of creating a meeting."""
    title = title.strip()
    if not title:
        raise AppError("E-GEN-03", 422, fields=["title"])
    if not consent:  # BR-05 / ING-06 / TC-09
        raise AppError("E-GEN-03", 422, fields=["consent"])
    if meeting_date > today_ist() + timedelta(days=1):  # BR-07
        raise AppError("E-GEN-03", 422, fields=["meeting_date"])
    return title, _clean_participants(participants)


def _clean_participants(raw: list[str]) -> list[str]:
    names = [p.strip() for p in raw if p.strip()]
    if len(names) > 20 or any(len(n) > 60 for n in names):
        raise AppError("E-GEN-03", 422, fields=["participants"])
    return list(dict.fromkeys(names))


async def _read_limited(upload: UploadFile, limit_bytes: int) -> bytes:
    data = await upload.read(limit_bytes + 1)  # never read more than limit + 1 into memory
    await upload.close()
    return data


async def _malware_scan(data: bytes, settings: Settings) -> None:
    """RR-5: when enabled, refuse infected files (E-UPL-06) and anything clamd cannot vouch for."""
    if not settings.malware_scan_enabled:
        return
    try:
        signature = await scan_bytes(
            data,
            host=settings.clamd_host,
            port=settings.clamd_port,
            timeout_s=settings.clamd_timeout_s,
        )
    except ScanUnavailable as exc:
        log.warning("malware_scan_unavailable", extra={"error_type": str(exc)})
        raise AppError("E-GEN-04", 503) from exc
    if signature is not None:
        log.warning("upload_blocked_malware", extra={"error_type": signature[:100]})
        raise AppError("E-UPL-06", 422)


@router.post(
    "",
    status_code=201,
    response_model=MeetingCreated,
    dependencies=[Depends(rate_limit("create_meeting", 20, 3600))],  # provider cost (SA-03)
)
async def create_meeting(
    title: Annotated[str, Form(min_length=1, max_length=120)],
    meeting_date: Annotated[date, Form()],
    source_type: Annotated[Literal["audio", "video", "transcript_file", "pasted_text"], Form()],
    consent: Annotated[bool, Form()] = False,
    participants: Annotated[list[str] | None, Form()] = None,
    terms: Annotated[list[str] | None, Form()] = None,
    text: Annotated[str | None, Form()] = None,
    file: Annotated[UploadFile | None, File()] = None,
    workspace_id: Annotated[uuid.UUID | None, Form()] = None,
    template: Annotated[str, Form()] = "general",
    series_id: Annotated[uuid.UUID | None, Form()] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> MeetingCreated:
    title, names = _check_details(title, meeting_date, consent, participants or [])
    await check_workspace(session, user, workspace_id)  # TEAM-03
    # STT-05 names and terms: audio/video only (FSD S-04); checked before reading any upload.
    vocabulary = _clean_terms(terms or []) if source_type in ("audio", "video") else []

    meeting_id = uuid.uuid4()
    row: dict[str, object] = {
        "id": meeting_id,
        "user_id": user.id,
        "title": title,
        "meeting_date": meeting_date,
        "participants": names,
        "source_type": source_type,
        "template": template,
        "series_id": series_id,
        "consent_confirmed_at": datetime.now(UTC),
        "workspace_id": workspace_id,
    }
    audio: tuple[str, bytes, str] | None = None
    transcript: str | None = None
    parsed: list | None = None

    if source_type in ("audio", "video"):
        if not settings.audio_upload_via_api:  # hosted: signed direct uploads only (DD-02)
            raise AppError("E-GEN-03", 422, fields=["file"])
        if file is None or not file.filename:
            raise AppError("E-GEN-03", 422, fields=["file"])
        data = await _read_limited(file, settings.max_upload_mb * MB)
        if source_type == "video":
            ext = validate_video(file.filename, file.content_type, data, max_mb=settings.max_upload_mb)
        else:
            ext = validate_audio(file.filename, file.content_type, data, max_mb=settings.max_upload_mb)
        seconds = check_audio_duration(data, ext, max_min=settings.max_audio_min)  # ING-05
        await check_audio_cap(  # OPS-02 / BR-18
            session,
            user.id,
            cap_minutes=settings.monthly_audio_minutes,
            today=today_ist(),
            new_seconds=seconds or 0,
        )
        await _malware_scan(data, settings)
        path = f"{user.id}/{meeting_id}/{uuid.uuid4()}.{ext}"  # BR-03
        row |= {
            "file_path": path,
            "original_filename": file.filename[:255],
            "file_size_bytes": len(data),
            "duration_seconds": round(seconds) if seconds else None,
            "status": "draft",
        }
        row["vocabulary"] = vocabulary
        audio = (path, data, MEDIA_CONTENT_TYPE.get(ext, "application/octet-stream"))
    elif source_type == "transcript_file":
        if file is None or not file.filename:
            raise AppError("E-GEN-03", 422, fields=["file"])
        data = await _read_limited(file, TRANSCRIPT_MAX_MB * MB)
        await _malware_scan(data, settings)  # before parsing (DOCX is a zip)
        parsed = parse_transcript_file(
            file.filename, file.content_type, data, max_chars=settings.max_transcript_chars
        )
        row |= {"original_filename": file.filename[:255], "file_size_bytes": len(data)}
    else:
        transcript = validate_text(text or "", max_chars=settings.max_transcript_chars)

    await session.execute(insert(Meeting).values(**row))
    if transcript is not None or parsed is not None:
        segments = parsed if parsed is not None else parse_transcript_text(transcript or "")
        if not segments:
            raise AppError("E-UPL-04", 400)
        await session.execute(
            insert(TranscriptSegment),
            [
                {
                    "meeting_id": meeting_id,
                    "idx": s.idx,
                    "start_ms": s.start_ms,
                    "end_ms": s.end_ms,
                    "speaker": s.speaker,
                    "text": s.text,
                    "original_text": s.text,
                }
                for s in segments
            ],
        )
    elif audio is not None:
        path, data, content_type = audio
        await storage.upload(path, data, content_type)  # failure rolls back the row

    status = "uploaded"
    await session.execute(update(Meeting).where(Meeting.id == meeting_id).values(status=status))
    # Durable queue (T-08): the job is committed atomically with the meeting.
    await jobs.enqueue(session, meeting_id, jobs.TRANSCRIBE if audio else jobs.ANALYZE)
    await track(  # ENG-03 (no content: type and a duration bucket only)
        "meeting_created",
        user.id,
        source_type=source_type,
        duration_bucket=duration_bucket(row.get("duration_seconds")),  # type: ignore[arg-type]
    )
    return MeetingCreated(id=meeting_id, status=status)


# ---------- direct audio uploads (DD-02, ADR-003) ----------


@router.post(
    "/uploads",
    status_code=201,
    response_model=UploadTicket,
    dependencies=[Depends(rate_limit("create_meeting", 20, 3600))],  # same budget as uploads
)
async def request_upload(
    body: UploadRequest,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> UploadTicket:
    """Step 1: check the details and the declared file, create a draft meeting and return a
    one-time signed URL; the browser uploads the audio straight to storage (no audio body here)."""
    title, names = _check_details(body.title, body.meeting_date, body.consent, body.participants)
    vocabulary = _clean_terms(body.terms)
    if body.source_type == "video":
        ext = check_video_upload(
            body.filename, body.content_type, body.size_bytes, max_mb=settings.max_upload_mb
        )
    else:
        ext = check_audio_upload(
            body.filename, body.content_type, body.size_bytes, max_mb=settings.max_upload_mb
        )
    await check_workspace(session, user, body.workspace_id)  # TEAM-03
    await check_audio_cap(  # OPS-02: refuse early when this month's minutes are used up
        session, user.id, cap_minutes=settings.monthly_audio_minutes, today=today_ist()
    )
    meeting_id = uuid.uuid4()
    path = f"{user.id}/{meeting_id}/{uuid.uuid4()}.{ext}"  # BR-03
    await session.execute(
        insert(Meeting).values(
            id=meeting_id,
            user_id=user.id,
            workspace_id=body.workspace_id,
            title=title,
            meeting_date=body.meeting_date,
            participants=names,
            vocabulary=vocabulary,
            template=body.template,
            series_id=body.series_id,
            source_type=body.source_type,
            consent_confirmed_at=datetime.now(UTC),
            file_path=path,
            original_filename=body.filename[:255],
            file_size_bytes=body.size_bytes,
            status="draft",
        )
    )
    try:
        url = await storage.create_upload_url(path)
    except StorageError as exc:
        raise AppError("E-GEN-01", 503) from exc  # the draft row is rolled back
    return UploadTicket(
        id=meeting_id, upload_url=settings.storage_public_base + url, expires_in=UPLOAD_URL_TTL_S
    )


async def _discard_draft(meeting_id: uuid.UUID, path: str, storage: Storage) -> None:
    """A finalise check failed: remove the object and the draft so nothing unchecked remains."""
    with contextlib.suppress(StorageError):
        await storage.delete([path])
    async with service_session() as s:
        await s.execute(delete(Meeting).where(Meeting.id == meeting_id, Meeting.status == "draft"))


@router.post("/{meeting_id}/finalize", response_model=MeetingCreated)
async def finalize_upload(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    storage: Storage = Depends(get_storage),
    settings: Settings = Depends(get_settings),
) -> MeetingCreated:
    """Step 3: check the stored object exactly like an upload through the API (type, magic
    bytes, size, duration, optional malware scan), then queue transcription."""
    meeting = await get_owned_meeting(session, user, meeting_id)
    if meeting.source_type not in ("audio", "video") or meeting.status != "draft":
        raise AppError("E-GEN-04", 409)
    try:
        path = owned_path(user.id, meeting.id, meeting.file_path)
        data = await storage.download(path or "")
    except StorageError as exc:
        raise AppError("E-GEN-04", 409) from exc  # not uploaded (yet)
    ext_of_name = meeting.file_path.rsplit(".", 1)[-1]
    try:
        content_type = MEDIA_CONTENT_TYPE.get(ext_of_name, "application/octet-stream")
        if meeting.source_type == "video":
            validate_video(
                f"upload.{ext_of_name}",
                content_type,
                data,
                max_mb=settings.max_upload_mb,
            )
        else:
            validate_audio(
                f"upload.{ext_of_name}",
                content_type,
                data,
                max_mb=settings.max_upload_mb,
            )
        seconds = check_audio_duration(data, ext_of_name, max_min=settings.max_audio_min)
        await check_audio_cap(  # OPS-02 / BR-18; the draft itself is not counted
            session,
            user.id,
            cap_minutes=settings.monthly_audio_minutes,
            today=today_ist(),
            new_seconds=seconds or 0,
        )
        await _malware_scan(data, settings)
    except AppError:
        await _discard_draft(meeting.id, path or "", storage)
        raise
    await session.execute(
        update(Meeting)
        .where(Meeting.id == meeting.id)
        .values(
            status="uploaded",
            file_size_bytes=len(data),
            duration_seconds=round(seconds) if seconds else None,
        )
    )
    await jobs.enqueue(session, meeting.id, jobs.TRANSCRIBE)  # committed with the status
    await track(
        "meeting_created", user.id, source_type="audio", duration_bucket=duration_bucket(seconds)
    )
    return MeetingCreated(id=meeting.id, status="uploaded")


# ---------- read, status, retry, delete (D-09) ----------

MAX_USER_RETRIES = 3  # FSD §3
PROGRESS = {
    "draft": 5,
    "uploaded": 10,
    "transcribing": 40,
    "analyzing": 75,
    "completed": 100,
    "failed": 100,
}
OPEN_STATUSES = ("pending", "in_progress")


async def get_owned_meeting(session: AsyncSession, user: CurrentUser, meeting_id: uuid.UUID):
    """RLS limits rows to the caller; the user_id filter is a second layer. 404 otherwise."""
    meeting = (
        await session.execute(
            select(Meeting).where(Meeting.id == meeting_id, Meeting.user_id == user.id)
        )
    ).scalar_one_or_none()
    if meeting is None:
        raise not_found()
    return meeting


async def check_workspace(session: AsyncSession, user: CurrentUser, workspace_id) -> None:
    """TEAM-03: a meeting can only be put in a workspace the user belongs to."""
    if workspace_id is None:
        return
    member = await session.scalar(
        select(WorkspaceMember.user_id).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user.id
        )
    )
    if member is None:
        raise AppError("E-GEN-03", 422, fields=["workspace_id"])


def visible_to(user: CurrentUser):
    """Meetings the user may read: their own and those of workspaces they belong to (TEAM-02).
    RLS enforces the same rule; this is the application-level second layer."""
    member_of = select(WorkspaceMember.workspace_id).where(WorkspaceMember.user_id == user.id)
    return or_(Meeting.user_id == user.id, Meeting.workspace_id.in_(member_of))


async def get_visible_meeting(session: AsyncSession, user: CurrentUser, meeting_id: uuid.UUID):
    """For read-only views (detail, status, transcript, export). 404 otherwise."""
    meeting = (
        await session.execute(select(Meeting).where(Meeting.id == meeting_id, visible_to(user)))
    ).scalar_one_or_none()
    if meeting is None:
        raise not_found()
    return meeting


async def is_workspace_admin(session: AsyncSession, workspace_id, user_id: uuid.UUID) -> bool:
    if workspace_id is None:
        return False
    role = await session.scalar(
        select(WorkspaceMember.role).where(
            WorkspaceMember.workspace_id == workspace_id, WorkspaceMember.user_id == user_id
        )
    )
    return role == "admin"


def _error_message(code: str | None, settings: Settings) -> str | None:
    if not code:
        return None
    limits = {"E-UPL-02": settings.max_upload_mb, "E-UPL-03": settings.max_audio_min}
    return message_for(code, limit=limits.get(code, ""), request_id="-")


def like_pattern(term: str) -> str:
    """Case-insensitive 'contains' pattern with LIKE wildcards in user input escaped."""
    escaped = term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


@router.get("", response_model=MeetingList)
async def list_meetings(
    q: Annotated[str | None, Query(max_length=100)] = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    content: bool = False,
    space: Annotated[str | None, Query(max_length=40)] = None,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> MeetingList:
    """Own meetings, newest first; optional title search and date range (HIS-02, T-18). With
    content=true, `q` searches inside transcripts and notes instead, best match first, each
    result with a snippet (HIS-03)."""
    if content and q and q.strip():
        # Full-text search is the heaviest read query: its own per-user limit (audit v3).
        await limits.limiter.acheck(f"search:{user.id}", SEARCH_LIMIT_PER_HOUR, 3600)
        return await _content_search(session, user, q.strip(), date_from, date_to, space)
    open_tasks = (
        select(ActionItem.meeting_id, func.count().label("n"))
        .where(ActionItem.status.in_(OPEN_STATUSES))
        .group_by(ActionItem.meeting_id)
        .subquery()
    )
    rows = await session.execute(
        select(Meeting, func.coalesce(open_tasks.c.n, 0))
        .outerjoin(open_tasks, open_tasks.c.meeting_id == Meeting.id)
        .where(*_meeting_filters(user, q, date_from, date_to, space))
        .order_by(Meeting.meeting_date.desc(), Meeting.created_at.desc())
        .limit(200)
    )
    return MeetingList(
        items=[
            MeetingSummary(
                id=m.id,
                title=m.title,
                meeting_date=m.meeting_date,
                status=m.status,
                source_type=m.source_type,
                duration_seconds=m.duration_seconds,
                open_tasks=n,
                created_at=m.created_at,
                workspace_id=m.workspace_id,
                is_sample=m.is_sample,
            )
            for m, n in rows.all()
        ]
    )


SEARCH_LIMIT_PER_HOUR = 600  # ~1 search every 6 s for an hour (searches are debounced 300 ms)
HIT_START, HIT_END = "\u27e6", "\u27e7"  # ⟦ ⟧: marks hits in snippets (rendered as plain text)
CONTENT_SEARCH_SQL = sql_text(
    """
    with q as (select websearch_to_tsquery('english', :q) as query),
    hits as (
      select s.meeting_id, s.text as body,
             ts_rank(to_tsvector('english', s.text), q.query) as rank
        from public.transcript_segments s, q
       where to_tsvector('english', s.text) @@ q.query
      union all
      select d.meeting_id, d.decision_text,
             ts_rank(to_tsvector('english', d.decision_text), q.query)
        from public.decisions d, q
       where to_tsvector('english', d.decision_text) @@ q.query
      union all
      select t.meeting_id, t.task_text, ts_rank(to_tsvector('english', t.task_text), q.query)
        from public.action_items t, q
       where to_tsvector('english', t.task_text) @@ q.query
      union all
      select n.meeting_id, n.body, ts_rank(to_tsvector('english', n.body), q.query)
        from (
          select a.meeting_id,
                 concat_ws(' ', a.overview,
                   (select string_agg(concat_ws(' ', k ->> 'topic', (
                       select string_agg(p, ' ')
                         from jsonb_array_elements_text(k -> 'points') p)), ' ')
                      from jsonb_array_elements(a.key_points) k),
                   (select string_agg(oq, ' ') from jsonb_array_elements_text(a.open_questions) oq)
                 ) as body
            from public.analyses a
           where a.is_current
        ) n, q
       where to_tsvector('english', n.body) @@ q.query
      union all
      select m.id, m.title, ts_rank(to_tsvector('english', m.title), q.query) * 2
        from public.meetings m, q
       where to_tsvector('english', m.title) @@ q.query
    ),
    best as (
      select distinct on (meeting_id) meeting_id, body, rank
        from hits order by meeting_id, rank desc
    )
    select b.meeting_id, b.rank,
           ts_headline('english', b.body, q.query,
             'StartSel=\u27e6, StopSel=\u27e7, MaxWords=30, MinWords=10, MaxFragments=1') as snippet
      from best b, q
     order by b.rank desc
     limit 50
    """
)


async def _content_search(
    session: AsyncSession,
    user: CurrentUser,
    q: str,
    date_from: date | None,
    date_to: date | None,
    space: str | None = None,
) -> MeetingList:
    """HIS-03. Runs in the user's session, so RLS limits every table to their own rows; the
    meeting filters below are a second layer (and drop drafts)."""
    hits = (await session.execute(CONTENT_SEARCH_SQL, {"q": q})).all()
    if not hits:
        return MeetingList(items=[])
    snippets = {h.meeting_id: " ".join((h.snippet or "").split()) for h in hits}
    order = {h.meeting_id: i for i, h in enumerate(hits)}
    open_tasks = (
        select(ActionItem.meeting_id, func.count().label("n"))
        .where(ActionItem.status.in_(OPEN_STATUSES))
        .group_by(ActionItem.meeting_id)
        .subquery()
    )
    rows = await session.execute(
        select(Meeting, func.coalesce(open_tasks.c.n, 0))
        .outerjoin(open_tasks, open_tasks.c.meeting_id == Meeting.id)
        .where(
            Meeting.id.in_(list(order)), *_meeting_filters(user, None, date_from, date_to, space)
        )
    )
    found = sorted(rows.all(), key=lambda r: order[r[0].id])
    return MeetingList(
        items=[
            MeetingSummary(
                id=m.id,
                title=m.title,
                meeting_date=m.meeting_date,
                status=m.status,
                source_type=m.source_type,
                duration_seconds=m.duration_seconds,
                open_tasks=n,
                created_at=m.created_at,
                snippet=snippets.get(m.id),
                workspace_id=m.workspace_id,
                is_sample=m.is_sample,
            )
            for m, n in found
        ]
    )


def _meeting_filters(
    user: CurrentUser,
    q: str | None,
    date_from: date | None,
    date_to: date | None,
    space: str | None = None,
) -> list:
    filters = [visible_to(user), Meeting.status != "draft"]  # TEAM-02; DD-02 drafts
    if space == "personal":  # TEAM-03: "personal" or a workspace id
        filters += [Meeting.user_id == user.id, Meeting.workspace_id.is_(None)]
    elif space:
        try:
            filters.append(Meeting.workspace_id == uuid.UUID(space))
        except ValueError as exc:
            raise AppError("E-GEN-03", 422, fields=["space"]) from exc
    if q and q.strip():
        filters.append(Meeting.title.ilike(like_pattern(q.strip()), escape="\\"))
    if date_from:
        filters.append(Meeting.meeting_date >= date_from)
    if date_to:
        filters.append(Meeting.meeting_date <= date_to)
    return filters


@router.get("/{meeting_id}", response_model=MeetingDetail)
async def get_meeting_route(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    settings: Settings = Depends(get_settings),
) -> MeetingDetail:
    detail = await get_meeting(meeting_id, user=user, session=session, settings=settings)
    if detail.status == "completed":
        await track("notes_viewed", user.id)  # ENG-03
    return detail


async def get_meeting(
    meeting_id: uuid.UUID,
    *,
    user: CurrentUser,
    session: AsyncSession,
    settings: Settings,
) -> MeetingDetail:
    m = await get_visible_meeting(session, user, meeting_id)
    analysis = (
        await session.execute(
            select(Analysis)
            .where(Analysis.meeting_id == m.id, Analysis.is_current.is_(True))
            .order_by(Analysis.created_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    starts = dict(
        (
            await session.execute(
                select(TranscriptSegment.idx, TranscriptSegment.start_ms).where(
                    TranscriptSegment.meeting_id == m.id
                )
            )
        ).all()
    )
    decisions = (
        await session.execute(
            select(Decision)
            .where(Decision.meeting_id == m.id)
            .order_by(Decision.segment_idx.asc().nulls_last(), Decision.created_at)
        )
    ).scalars()
    items = (
        await session.execute(
            select(ActionItem)
            .where(ActionItem.meeting_id == m.id)
            .order_by(ActionItem.segment_idx.asc().nulls_last(), ActionItem.created_at)
        )
    ).scalars()
    return MeetingDetail(
        id=m.id,
        title=m.title,
        meeting_date=m.meeting_date,
        participants=list(m.participants),
        status=m.status,
        source_type=m.source_type,
        original_filename=m.original_filename,
        duration_seconds=m.duration_seconds,
        error_stage=m.error_stage,
        error_code=m.error_code,
        error_message=_error_message(m.error_code, settings),
        attempts=m.attempts,
        created_at=m.created_at,
        processed_at=m.processed_at,
        analysis=analysis_out(analysis) if analysis else None,
        decisions=[decision_out(d, starts) for d in decisions],
        action_items=[action_item_out(a, starts) for a in items],
        speaker_names=dict(m.speaker_names or {}),
        workspace_id=m.workspace_id,
        workspace_name=(
            await session.scalar(select(Workspace.name).where(Workspace.id == m.workspace_id))
            if m.workspace_id
            else None
        ),
        is_sample=m.is_sample,
        is_owner=m.user_id == user.id,
        can_delete=m.user_id == user.id
        or await is_workspace_admin(session, m.workspace_id, user.id),
        template=getattr(m, "template", "general") or "general",
        series_id=getattr(m, "series_id", None),
    )


def analysis_out(analysis: Analysis) -> AnalysisOut:
    return AnalysisOut(
        overview=analysis.overview,
        key_points=analysis.key_points,
        open_questions=analysis.open_questions,
        provider=analysis.provider,
        model=analysis.model,
        prompt_version=analysis.prompt_version,
        created_at=analysis.created_at,
        edited_sections=list(analysis.edited_sections or []),
    )


def decision_out(d: Decision, starts: dict[int, int | None]) -> DecisionOut:
    return DecisionOut(
        id=d.id,
        decision_text=d.decision_text,
        evidence=d.evidence,
        segment_idx=d.segment_idx,
        start_ms=starts.get(d.segment_idx),  # type: ignore[arg-type]
        needs_review=d.needs_review,
        confirmed=d.confirmed,
        edited_by_user=d.edited_by_user,
        source=d.source,
    )


def action_item_out(a: ActionItem, starts: dict[int, int | None]) -> ActionItemOut:
    return ActionItemOut(
        id=a.id,
        task_text=a.task_text,
        owner=a.owner,
        owner_user_id=a.owner_user_id,
        due_date=a.due_date,
        due_date_text=a.due_date_text,
        status=a.status,
        evidence=a.evidence,  # type: ignore[arg-type]
        segment_idx=a.segment_idx,
        start_ms=starts.get(a.segment_idx) if a.segment_idx is not None else None,
        confidence=a.confidence,
        needs_review=a.needs_review,
        confirmed=a.confirmed,
        edited_by_user=a.edited_by_user,
        source=a.source,
    )


@router.get("/{meeting_id}/status", response_model=MeetingStatus)
async def get_status(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    settings: Settings = Depends(get_settings),
) -> MeetingStatus:
    m = await get_visible_meeting(session, user, meeting_id)
    running = m.status in RUNNING
    return MeetingStatus(
        status=m.status,
        stage=m.error_stage if m.status == "failed" else (m.status if running else None),
        error_code=m.error_code,
        error_message=_error_message(m.error_code, settings),
        progress=PROGRESS.get(m.status, 0),
        attempts=m.attempts,
    )


@router.get("/{meeting_id}/transcript", response_model=Transcript)
async def get_transcript(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> Transcript:
    m = await get_visible_meeting(session, user, meeting_id)
    rows = (
        await session.execute(
            select(TranscriptSegment)
            .where(TranscriptSegment.meeting_id == m.id)
            .order_by(TranscriptSegment.idx)
        )
    ).scalars()
    return Transcript(segments=[segment_out(r, m.speaker_names) for r in rows])


@router.get("/{meeting_id}/media")
async def get_meeting_media(
    meeting_id: uuid.UUID,
    request: Request,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    storage: Storage = Depends(get_storage),
) -> Response:
    """Stream audio or video recording for the meeting with HTTP Range scrubbing support."""
    m = await get_visible_meeting(session, user, meeting_id)
    if not m.file_path or m.source_type not in ("audio", "video"):
        raise not_found()
    path = owned_path(m.user_id, m.id, m.file_path)
    if not path:
        raise not_found()
    try:
        data = await storage.download(path)
    except StorageError as exc:
        raise not_found() from exc

    ext = m.file_path.rsplit(".", 1)[-1].lower()
    media_type = MEDIA_CONTENT_TYPE.get(ext, "application/octet-stream")
    file_size = len(data)

    range_header = request.headers.get("range")
    if range_header:
        try:
            unit, _, spec = range_header.partition("=")
            if unit.strip().lower() == "bytes":
                start_str, _, end_str = spec.partition("-")
                start = int(start_str.strip()) if start_str.strip() else 0
                end = int(end_str.strip()) if end_str.strip() else file_size - 1
                if 0 <= start < file_size and end >= start:
                    end = min(end, file_size - 1)
                    content_length = end - start + 1
                    headers = {
                        "Content-Range": f"bytes {start}-{end}/{file_size}",
                        "Accept-Ranges": "bytes",
                        "Content-Length": str(content_length),
                    }
                    return Response(
                        content=data[start : end + 1],
                        status_code=206,
                        headers=headers,
                        media_type=media_type,
                    )
        except Exception:
            pass

    headers = {
        "Accept-Ranges": "bytes",
        "Content-Length": str(file_size),
    }
    return Response(content=data, status_code=200, headers=headers, media_type=media_type)


def segment_out(r: TranscriptSegment, names: dict[str, str] | None = None) -> SegmentOut:
    return SegmentOut(
        idx=r.idx,
        start_ms=r.start_ms,
        end_ms=r.end_ms,
        speaker=speaker_name(r.speaker, names or {}),
        speaker_label=r.speaker,
        text=r.text,
        original_text=r.original_text,
        edited=r.text != r.original_text,
    )


def speaker_name(label: str | None, names: dict[str, str]) -> str | None:
    """STT-04: the user's name for a speaker label, or the label itself."""
    return names.get(label, label) if label else label


@router.patch("/{meeting_id}", response_model=MeetingDetail)
async def update_meeting(
    meeting_id: uuid.UUID,
    body: MeetingPatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    settings: Settings = Depends(get_settings),
) -> MeetingDetail:
    """Rename the meeting (S-05 header) or its speakers (STT-04). Speaker names apply to the
    transcript view and to the next analysis (regenerate); stored segments keep their labels."""
    m = await get_owned_meeting(session, user, meeting_id)
    changes = body.model_dump(exclude_unset=True, exclude_none=True)
    if not changes:
        raise AppError("E-GEN-03", 422, fields=["title", "speaker_names", "workspace_id"])
    if "workspace_id" in changes:  # TEAM-03: personal -> workspace, never back or across
        if m.workspace_id is not None:
            raise AppError("E-GEN-04", 409)
        await check_workspace(session, user, changes["workspace_id"])
        m.workspace_id = changes["workspace_id"]
    if "title" in changes:
        title = " ".join(changes["title"].split())
        if not title:
            raise AppError("E-GEN-03", 422, fields=["title"])
        m.title = title
    if "speaker_names" in changes:
        labels = set(
            (
                await session.execute(
                    select(TranscriptSegment.speaker)
                    .where(
                        TranscriptSegment.meeting_id == m.id, TranscriptSegment.speaker.is_not(None)
                    )
                    .distinct()
                )
            ).scalars()
        )
        if any(k not in labels for k in changes["speaker_names"]):
            raise AppError("E-GEN-03", 422, fields=["speaker_names"])
        names = dict(m.speaker_names or {})
        for label, name in changes["speaker_names"].items():
            clean = " ".join(name.split())
            if clean and clean != label:
                names[label] = clean
            else:
                names.pop(label, None)
        m.speaker_names = names
    await session.flush()
    return await get_meeting(meeting_id, user=user, session=session, settings=settings)


@router.patch("/{meeting_id}/transcript", response_model=Transcript)
async def edit_transcript(
    meeting_id: uuid.UUID,
    body: TranscriptPatch,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> Transcript:
    """REV-05: edit segment text; `original_text` is never changed ("View original"). Evidence of
    AI items that are neither confirmed nor edited is checked again against the new text, and
    any that no longer matches is flagged for review (BR-11)."""
    m = await get_owned_meeting(session, user, meeting_id)
    if m.status != "completed":
        raise AppError("E-GEN-04", 409)  # never while the worker may be reading the transcript
    rows = list(
        (
            await session.execute(
                select(TranscriptSegment)
                .where(TranscriptSegment.meeting_id == m.id)
                .order_by(TranscriptSegment.idx)
                .with_for_update()
            )
        ).scalars()
    )
    by_idx = {r.idx: r for r in rows}
    edits = {e.idx: " ".join(e.text.split()) for e in body.segments}
    unknown = [i for i in edits if i not in by_idx]
    if unknown or any(not t for t in edits.values()):
        raise AppError("E-GEN-03", 422, fields=["segments"])
    for idx, new_text in edits.items():
        by_idx[idx].text = new_text

    texts = [r.text for r in rows]
    for model in (Decision, ActionItem):
        items = (
            await session.execute(
                select(model).where(
                    model.meeting_id == m.id,
                    model.source == "ai",
                    model.confirmed.is_(False),
                    model.edited_by_user.is_(False),
                    model.evidence.is_not(None),
                )
            )
        ).scalars()
        for item in items:
            if not verify_evidence(item.evidence or "", texts, item.segment_idx).verified:
                item.needs_review = True
    await session.flush()
    return Transcript(segments=[segment_out(r, m.speaker_names) for r in rows])


@router.post(
    "/{meeting_id}/retry",
    status_code=202,
    response_model=MeetingStatus,
    dependencies=[Depends(rate_limit("retry", 10, 3600))],
)
async def retry_meeting(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> MeetingStatus:
    m = await get_owned_meeting(session, user, meeting_id)
    # Resume at the stage that failed (FSD §3): audio that failed in transcription restarts there.
    restart = "uploaded" if m.error_stage == "transcribing" else "analyzing"
    # Atomic check-and-set: two concurrent Retry clicks cannot both start processing.
    attempts = (
        await session.execute(
            update(Meeting)
            .where(
                Meeting.id == m.id,
                Meeting.status == "failed",
                Meeting.attempts < MAX_USER_RETRIES,
            )
            .values(
                status=restart,
                attempts=Meeting.attempts + 1,
                error_code=None,
                error_stage=None,
                stt_job_id=None,  # a fresh provider job after a failed transcription
            )
            .returning(Meeting.attempts)
            .execution_options(synchronize_session=False)
        )
    ).scalar_one_or_none()
    if attempts is None:
        raise AppError("E-GEN-04", 409)
    await jobs.enqueue(session, m.id, jobs.TRANSCRIBE if restart == "uploaded" else jobs.ANALYZE)
    return MeetingStatus(
        status=restart,
        stage=restart,
        error_code=None,
        error_message=None,
        progress=PROGRESS[restart],
        attempts=attempts,
    )


@router.post(
    "/{meeting_id}/regenerate",
    status_code=202,
    response_model=MeetingStatus,
    dependencies=[Depends(rate_limit("regenerate", 10, 3600))],
)
async def regenerate_analysis(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
) -> MeetingStatus:
    """AI-11: run the analysis again on the current transcript. The worker replaces only AI
    items that are unconfirmed and unedited; the rest are kept and de-duplicated (BR-14)."""
    m = await get_owned_meeting(session, user, meeting_id)
    # Atomic check-and-set: only a completed meeting, and never twice at once.
    started = (
        await session.execute(
            update(Meeting)
            .where(Meeting.id == m.id, Meeting.status == "completed")
            .values(status="analyzing", error_code=None, error_stage=None)
            .returning(Meeting.attempts)
            .execution_options(synchronize_session=False)
        )
    ).scalar_one_or_none()
    if started is None:
        raise AppError("E-GEN-04", 409)
    await jobs.enqueue(session, m.id, jobs.ANALYZE)
    return MeetingStatus(
        status="analyzing",
        stage="analyzing",
        error_code=None,
        error_message=None,
        progress=PROGRESS["analyzing"],
        attempts=started,
    )


@router.delete("/{meeting_id}", status_code=204)
async def delete_meeting(
    meeting_id: uuid.UUID,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    storage: Storage = Depends(get_storage),
) -> None:
    """BR-16: storage object, rows (cascade) and a content-free deletion_log entry. The owner,
    or an admin of the meeting's workspace (TEAM-02), may delete."""
    m = await get_visible_meeting(session, user, meeting_id)
    if m.user_id != user.id and not await is_workspace_admin(session, m.workspace_id, user.id):
        raise AppError("E-GEN-04", 409)
    if m.file_path:
        try:
            await storage.delete([owned_path(m.user_id, m.id, m.file_path)])  # type: ignore[list-item]
        except StorageError as exc:
            log.error("storage delete failed", extra={"meeting_id": str(m.id)})
            raise AppError("E-GEN-01", 500) from exc
    await session.execute(delete(Meeting).where(Meeting.id == m.id))
    await session.commit()
    async with service_session() as s:  # deletion_log has no client policies (audit only)
        reason = "user_delete" if m.user_id == user.id else "workspace_admin_delete"
        s.add(DeletionLog(user_id=m.user_id, meeting_id=meeting_id, reason=reason))


@router.get(
    "/{meeting_id}/export",
    dependencies=[Depends(rate_limit("export", 120, 3600))],
)
async def export_meeting(
    meeting_id: uuid.UUID,
    format: Annotated[Literal["md", "pdf", "chat"], Query()] = "md",
    include_unconfirmed: bool = True,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Markdown (EXP-02), PDF (EXP-01) or chat text (EXP-03); same content, plain text only."""
    detail = await get_meeting(meeting_id, user=user, session=session, settings=settings)
    if detail.analysis is None:
        raise AppError("E-GEN-04", 409)
    export = ExportMeeting(
        title=detail.title,
        meeting_date=detail.meeting_date,
        duration_seconds=detail.duration_seconds,
        participants=detail.participants,
        overview=detail.analysis.overview,
        key_points=[t.model_dump() for t in detail.analysis.key_points],
        decisions=[
            ExportDecision(d.decision_text, d.evidence, d.start_ms, d.confirmed)
            for d in detail.decisions
        ],
        tasks=[
            ExportTask(t.task_text, t.owner, t.due_date, t.due_date_text, t.status, t.confirmed)
            for t in detail.action_items
        ],
        open_questions=detail.analysis.open_questions,
    )
    await track("export", user.id, format=format)  # ENG-03
    if format == "pdf":
        pdf = render_pdf(export, include_unconfirmed=include_unconfirmed)
        filename = pdf_filename(detail.title, detail.meeting_date)
        return Response(
            pdf,
            media_type="application/pdf",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    if format == "chat":
        return Response(
            render_chat(export, include_unconfirmed=include_unconfirmed),
            media_type="text/plain; charset=utf-8",
        )
    md = render_markdown(export, include_unconfirmed=include_unconfirmed)
    filename = f"meetwise-{detail.meeting_date.isoformat()}-{str(detail.id)[:8]}.md"
    return Response(
        md,
        media_type="text/markdown; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.post("/{meeting_id}/export-tasks", response_model=TaskExportResponse)
async def export_meeting_tasks(
    meeting_id: uuid.UUID,
    body: TaskExportRequest,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    settings: Settings = Depends(get_settings),
) -> TaskExportResponse:
    """Format confirmed action items for external issue trackers (GitHub, Linear, Jira, Markdown)."""
    detail = await get_meeting(meeting_id, user=user, session=session, settings=settings)
    items = detail.action_items
    if body.task_ids:
        target_ids = set(body.task_ids)
        items = [i for i in items if i.id in target_ids]

    export_items: list[TaskExportItem] = []
    lines: list[str] = [f"# Action Items: {detail.title} ({detail.meeting_date})", ""]

    for item in items:
        title = item.task_text
        labels = ["meetwise", f"priority:{item.confidence}"]
        if item.status == "completed":
            labels.append("status:done")
        elif item.status == "in_progress":
            labels.append("status:in-progress")
        else:
            labels.append("status:todo")

        body_parts = [
            f"**Action Item:** {item.task_text}",
            f"- **Assignee:** {item.owner or 'Unassigned'}",
            f"- **Due Date:** {item.due_date.isoformat() if item.due_date else (item.due_date_text or 'None')}",
            f"- **Confidence:** {item.confidence}",
        ]
        if item.evidence:
            body_parts.append(f"- **Evidence Quote:** > {item.evidence}")
        body_parts.append(f"\n*Source: MeetWise meeting [{detail.title}]({settings.frontend_origin}/meetings/{detail.id})*")

        rendered_body = "\n".join(body_parts)
        export_items.append(
            TaskExportItem(
                title=title,
                body=rendered_body,
                labels=labels,
                assignee=item.owner,
                due_date=item.due_date.isoformat() if item.due_date else item.due_date_text,
            )
        )

        lines.append(f"## [ ] {title}")
        lines.append(rendered_body)
        lines.append("")

    return TaskExportResponse(
        platform=body.platform,
        items=export_items,
        raw_markdown="\n".join(lines).strip(),
    )


@router.post("/{meeting_id}/follow-up", response_model=FollowUpEmailResponse)
async def generate_follow_up_email(
    meeting_id: uuid.UUID,
    body: FollowUpEmailRequest,
    user: CurrentUser = Depends(get_current_user),
    session: AsyncSession = Depends(get_user_session),
    settings: Settings = Depends(get_settings),
) -> FollowUpEmailResponse:
    """Draft and optionally send an executive follow-up email to meeting participants."""
    detail = await get_meeting(meeting_id, user=user, session=session, settings=settings)
    if detail.analysis is None:
        raise AppError("E-GEN-04", 409)

    subject = f"[Follow-up] {detail.title} - Key Decisions & Action Items"
    recipients = body.recipients or [p for p in detail.participants if "@" in p]

    text_lines = [
        "Hi team,",
        "",
        f"Here is a summary of the key outcomes from our meeting '{detail.title}' on {detail.meeting_date}:",
        "",
        "--- OVERVIEW ---",
        detail.analysis.overview,
        "",
        "--- KEY DECISIONS ---",
    ]
    if detail.decisions:
        for d in detail.decisions:
            text_lines.append(f"• {d.decision_text}")
    else:
        text_lines.append("• No formal decisions recorded.")

    text_lines.append("")
    text_lines.append("--- ACTION ITEMS ---")
    if detail.action_items:
        for a in detail.action_items:
            owner = a.owner or "Unassigned"
            due = a.due_date.isoformat() if a.due_date else (a.due_date_text or "No due date")
            text_lines.append(f"• [ ] {a.task_text} (Owner: {owner}, Due: {due})")
    else:
        text_lines.append("• No pending action items.")

    if detail.analysis.open_questions:
        text_lines.append("")
        text_lines.append("--- OPEN QUESTIONS ---")
        for q in detail.analysis.open_questions:
            text_lines.append(f"• {q}")

    text_lines.extend([
        "",
        f"Full recording, notes, and evidence verification: {settings.frontend_origin}/meetings/{detail.id}",
        "",
        "Best regards,",
        "MeetWise Assistant",
    ])
    body_text = "\n".join(text_lines)

    decisions_html = "".join(f"<li>{d.decision_text}</li>" for d in detail.decisions) or "<li><em>No formal decisions recorded.</em></li>"
    tasks_html = "".join(
        f"<li><strong>{a.task_text}</strong> &mdash; <em>Owner:</em> {a.owner or 'Unassigned'}, <em>Due:</em> {a.due_date or a.due_date_text or 'None'}</li>"
        for a in detail.action_items
    ) or "<li><em>No pending action items.</em></li>"
    questions_html = "".join(f"<li>{q}</li>" for q in detail.analysis.open_questions)

    body_html = f"""<div style="font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif; line-height: 1.6; color: #1e293b; max-width: 640px; margin: 0 auto;">
  <h2 style="color: #4338ca; border-bottom: 2px solid #e2e8f0; padding-bottom: 8px;">{detail.title}</h2>
  <p style="color: #64748b; font-size: 14px;">Meeting Date: {detail.meeting_date}</p>
  <div style="background-color: #f8fafc; border-left: 4px solid #6366f1; padding: 12px 16px; margin: 16px 0; border-radius: 4px;">
    <h3 style="margin-top: 0; color: #1e1b4b; font-size: 16px;">Executive Overview</h3>
    <p style="margin-bottom: 0;">{detail.analysis.overview}</p>
  </div>
  <h3 style="color: #1e1b4b; font-size: 16px; margin-top: 24px;">Key Decisions</h3>
  <ul style="padding-left: 20px;">{decisions_html}</ul>
  <h3 style="color: #1e1b4b; font-size: 16px; margin-top: 24px;">Action Items</h3>
  <ul style="padding-left: 20px;">{tasks_html}</ul>
  {f'<h3 style="color: #1e1b4b; font-size: 16px; margin-top: 24px;">Open Questions</h3><ul style="padding-left: 20px;">{questions_html}</ul>' if questions_html else ''}
  <hr style="border: none; border-top: 1px solid #e2e8f0; margin: 28px 0;" />
  <p style="font-size: 13px; color: #64748b;">
    View complete notes, audio playback, and verbatim transcript evidence: 
    <a href="{settings.frontend_origin}/meetings/{detail.id}" style="color: #4f46e5; font-weight: 500;">Open in MeetWise</a>
  </p>
</div>"""

    sent = False
    if body.send_email and recipients and email_enabled(settings):
        for to_addr in recipients:
            try:
                await send_email(to_addr, subject, body_text, body_html, kind="follow_up")
                sent = True
            except Exception as exc:
                log.warning("failed to send follow up email", extra={"to": to_addr, "error": str(exc)})

    return FollowUpEmailResponse(
        subject=subject,
        body_text=body_text,
        body_html=body_html,
        recipients=recipients,
        sent=sent,
    )
