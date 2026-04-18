"""Pydantic models for EPL season bundle — field names match JSON keys exactly."""

from __future__ import annotations

from pydantic import BaseModel, ConfigDict, HttpUrl


class ProvenanceLlm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    provider: str
    model: str


class Provenance(BaseModel):
    model_config = ConfigDict(extra="forbid")

    acquisition: str
    snapshot_ref: str | None
    llm: ProvenanceLlm


class LeaderStat(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: str
    category_label: str
    player: str
    team: str | None
    value: int | None


class TeamStanding(BaseModel):
    model_config = ConfigDict(extra="forbid")

    rank: int | None = None
    squad: str
    played: int | None = None
    wins: int | None = None
    draws: int | None = None
    losses: int | None = None
    goals_for: int | None = None
    goals_against: int | None = None
    goal_diff: int | None = None
    points: int | None = None


class EPLSeasonBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str
    extractor_version: str
    competition: str
    season_label: str
    source_url: HttpUrl
    page_title: str
    extracted_at_utc: str
    country: str | None
    tier_label: str | None
    gender: str | None
    league_structure_url: HttpUrl | str | None
    leaders: list[LeaderStat]
    standings: list[TeamStanding]
    warnings: list[str]
    provenance: Provenance
