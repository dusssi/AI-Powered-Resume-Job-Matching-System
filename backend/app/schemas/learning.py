"""Schemas for candidate learning-progress persistence."""

from datetime import datetime
from typing import Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    field_validator,
)

from ..models.learning import (
    LEARNING_COMPLETED,
    LEARNING_PLANNED,
    LEARNING_SAVED,
    LEARNING_STARTED,
)


def _tidy(value: str) -> str:
    return " ".join(value.split())


LearningStatus = Literal[
    LEARNING_SAVED,
    LEARNING_PLANNED,
    LEARNING_STARTED,
    LEARNING_COMPLETED,
]


class LearningItemIn(BaseModel):
    """Save a curated resource for a skill gap."""

    model_config = ConfigDict(extra="forbid")

    skill: str = Field(min_length=1, max_length=80)
    resource_key: str | None = Field(default=None, min_length=1, max_length=80)
    status: LearningStatus | None = None

    @field_validator("skill")
    @classmethod
    def _tidy_skill(cls, value):
        tidied = _tidy(value)

        if not tidied:
            raise ValueError(
                "Skill name must not be blank."
            )

        return tidied


class LearningStatusUpdate(BaseModel):
    """Update the honest lifecycle status of a saved item."""

    model_config = ConfigDict(extra="forbid")

    status: LearningStatus


class LearningItemOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    skill: str
    normalized_skill: str
    resource_key: str
    resource_title: str
    resource_provider: str
    resource_url: str
    resource_type: str | None
    status: str
    created_at: datetime
    updated_at: datetime


class LearningItemsOut(BaseModel):
    user_id: int
    item_count: int
    items: list[LearningItemOut]
