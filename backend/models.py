from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


class QuoteRequest(BaseModel):
    client_name: str
    event_date: date
    headcount: int = Field(gt=0)
    hours: int = Field(default=5, ge=1)
    uplight_count: int | None = Field(default=None, ge=0)
    moving_head_count: int | None = Field(default=None, ge=0)
    video_wall: Literal["none", "16x9", "8x12"] = "none"
    distance_miles: float = Field(default=0, ge=0)

    # rejects an event date in the past
    @field_validator("event_date")
    @classmethod
    def event_date_not_in_the_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("Event date cannot be in the past")
        return value


class StatusUpdate(BaseModel):
    status: Literal["draft", "sent", "accepted", "declined"]


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
