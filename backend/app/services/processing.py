"""Background processing of a meeting (demo: FastAPI BackgroundTasks, DD-01).

uploaded → transcribing (audio) → analyzing → completed | failed. Implemented in D-07/D-08.
"""

import logging
import uuid

log = logging.getLogger("meetwise.processing")


async def process_meeting(meeting_id: uuid.UUID) -> None:
    log.info("processing scheduled", extra={"meeting_id": str(meeting_id)})
