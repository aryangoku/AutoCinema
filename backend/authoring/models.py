"""Small, strict model-facing contracts and explicit build budgets."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

Name = Annotated[str, Field(min_length=1, max_length=90)]
Text = Annotated[str, Field(min_length=1, max_length=600)]
Role = Literal["manifest", "cable", "journal", "archive"]


class Data(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Character(Data):
    name: Name
    motive: Text


class Cast(Data):
    confidant: Character
    dockhand: Character
    archivist: Character


class StoryBible(Data):
    title: Name
    logline: Annotated[str, Field(min_length=1, max_length=240)]
    secret_truth: Text
    timeline: Annotated[list[Text], Field(min_length=3, max_length=5)]
    characters: Cast
    ending_name: Name
    limitations: Annotated[list[Text], Field(max_length=4)]


class StoryDraft(Data):
    status: Literal["ok", "unsupported"]
    reason: Annotated[str, Field(max_length=400)]
    bible: StoryBible | None


class Clue(Data):
    name: Name
    text: Text
    requires: Annotated[list[Role], Field(max_length=4)]


class EvidencePlan(Data):
    manifest: Clue
    cable: Clue
    journal: Clue
    archive: Clue


class DraftRequest(Data):
    request_id: Annotated[str, Field(pattern="^[a-f0-9]{32}$")]
    premise: Annotated[str, Field(min_length=20, max_length=2000)]
    seed: Annotated[int, Field(ge=0, le=2147483647)] = 1042
    tone: Literal["grounded cinematic", "quiet suspense", "coastal noir"] = "grounded cinematic"

    @field_validator("premise")
    @classmethod
    def meaningful_premise(cls, value: str) -> str:
        if len(value.strip()) < 20:
            raise ValueError("Describe the mystery in at least 20 characters.")
        return value.strip()


class Budget(Data):
    max_calls: Annotated[int, Field(ge=1, le=12)] = 6
    max_total_tokens: Annotated[int, Field(ge=500, le=100000)] = 32000
    max_output_tokens: Annotated[int, Field(ge=128, le=6000)] = 1800
    max_seconds: Annotated[float, Field(gt=0, le=1800)] = 360.0
    request_timeout: Annotated[float, Field(gt=0, le=300)] = 120.0
    max_cost_usd: Annotated[float, Field(ge=0, le=10)] = 0.0


class Usage(Data):
    input_tokens: Annotated[int, Field(ge=0)]
    output_tokens: Annotated[int, Field(ge=0)]
