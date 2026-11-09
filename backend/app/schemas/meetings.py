"""API response models for meetings."""

import uuid

from pydantic import BaseModel


class MeetingCreated(BaseModel):
    id: uuid.UUID
    status: str
