from datetime import date
from typing import Literal

from pydantic import BaseModel, Field, field_validator


# What the quote form sends. Pricing reads this; it does not talk to the database.
class QuoteRequest(BaseModel):
    client_name: str
    event_date: date
    headcount: int = Field(gt=0)                       # must be > 0
    hours: int = Field(default=5, ge=1)                # event length, at least 1
    # None means "they didn't pick a number" — pricing scales it from headcount.
    uplight_count: int | None = Field(default=None, ge=0)
    moving_head_count: int | None = Field(default=None, ge=0)
    video_wall: Literal["none", "16x9", "8x12"] = "none"
    distance_miles: float = Field(default=0, ge=0)     # from Edison, NJ (only used for video wall)

    @field_validator("event_date")
    @classmethod
    def event_date_not_in_the_past(cls, value: date) -> date:
        if value < date.today():
            raise ValueError("Event date cannot be in the past")
        return value


# Body of PATCH /quotes/{id}/status. Literal makes FastAPI reject any other word.
class StatusUpdate(BaseModel):
    status: Literal["draft", "sent", "accepted", "declined"]


# Body of POST /quotes/parse. Cap the length so a pasted novel can't be sent to the model.
class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
