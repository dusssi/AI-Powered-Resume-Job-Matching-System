"""Strict request contracts for candidate-owned resume evidence review."""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


class ResumeFactReviewIn(_Strict):
    action: Literal["confirm", "correct", "reject", "uncertain"]
    expected_revision: int = Field(ge=1)
    corrected_value: str | None = Field(default=None, min_length=1, max_length=4000)
    note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _action_fields(self):
        if self.action == "correct" and not self.corrected_value:
            raise ValueError("A corrected value is required for the correct action.")
        if self.action != "correct" and self.corrected_value is not None:
            raise ValueError("A corrected value is only allowed for the correct action.")
        return self


class ResumeConflictResolutionIn(_Strict):
    action: Literal["retain_value", "correct", "leave_unresolved"]
    expected_revision: int = Field(ge=1)
    selected_value_index: int | None = Field(default=None, ge=0)
    corrected_value: str | None = Field(default=None, min_length=1, max_length=4000)
    note: str | None = Field(default=None, max_length=1000)

    @model_validator(mode="after")
    def _action_fields(self):
        if self.action == "retain_value" and self.selected_value_index is None:
            raise ValueError("Select a competing value to retain.")
        if self.action == "correct" and not self.corrected_value:
            raise ValueError("A corrected value is required for the correct action.")
        if self.action == "leave_unresolved" and (self.selected_value_index is not None or self.corrected_value):
            raise ValueError("Leaving a conflict unresolved cannot select or correct a value.")
        if self.action == "retain_value" and self.corrected_value is not None:
            raise ValueError("A retained value cannot include a corrected value.")
        if self.action == "correct" and self.selected_value_index is not None:
            raise ValueError("A corrected resolution cannot select an existing value.")
        return self
