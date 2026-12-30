"""Unified normalized job schema shared across external job providers."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

JobProviderName = Literal["youth4work", "jobicy"]
JobLifecycleStatus = Literal["active", "closed", "unknown"]
RemoteStatus = Literal["remote_worldwide", "remote_regional", "onsite", "unknown"]


def make_qualified_id(provider: str, external_job_id: str | int) -> str:
    """Build a collision-free provider-qualified identifier, e.g. 'jobicy:173319'."""
    return f"{provider.strip().lower()}:{str(external_job_id).strip()}"


def parse_qualified_id(qualified_id: str) -> tuple[str | None, str]:
    """Split 'provider:external_id' into (provider, external_id), or (None, raw)."""
    raw = (qualified_id or "").strip()
    if ":" not in raw:
        return None, raw
    prov, ext = raw.split(":", 1)
    prov_clean = prov.strip().lower()
    if prov_clean in {"youth4work", "jobicy"} and ext.strip():
        return prov_clean, ext.strip()
    return None, raw


class UnifiedJobMatchBreakdown(BaseModel):
    """Deterministic compatibility breakdown (45% skills / 20% role / 15% exp / 5% edu / 15% pref)."""

    match_percentage: float
    matched_skills: list[str] = Field(default_factory=list)
    missing_skills: list[str] = Field(default_factory=list)
    preferred_skills: list[str] = Field(default_factory=list)
    experience_compatibility: str
    location_compatibility: str
    score_breakdown: dict[str, float] = Field(default_factory=dict)
    match_explanation: str


class UnifiedJobRecord(BaseModel):
    """Normalized job representation across Youth4work and Jobicy (zero invented fields)."""

    qualified_id: str
    external_job_id: str
    provider: JobProviderName
    title: str
    company: str
    location: str | None = None
    country: str | None = None
    job_description: str | None = None
    summary: str | None = None
    job_url: str | None = None
    application_url: str | None = None
    salary: str | None = None
    salary_min: int | None = None
    salary_max: int | None = None
    salary_currency: str | None = None
    salary_period: str | None = None
    job_type: str | None = None
    job_level: str | None = None
    industry: list[str] = Field(default_factory=list)
    skills: list[str] = Field(default_factory=list)
    published_date: str | None = None
    expiry_date: str | None = None
    remote_status: RemoteStatus = "unknown"
    job_status: JobLifecycleStatus = "unknown"
    fetched_at: datetime
    company_logo: str | None = None
    company_about: str | None = None
    company_website: str | None = None
    courses: list[str] = Field(default_factory=list)
    experience_years: str | None = None
    experience_min: float | None = None
    experience_max: float | None = None
    how_to_apply: str | None = None
    saved: bool = False
    match: UnifiedJobMatchBreakdown | None = None


class ProviderStatusItem(BaseModel):
    """Operational summary for a single external job provider."""

    provider: JobProviderName
    display_name: str
    status: Literal["operational", "degraded", "unavailable"]
    auth_required: bool = False
    count_returned: int = 0
    error_message: str | None = None
    checked_at: datetime
    attribution_url: str


class UnifiedDiscoveryResponse(BaseModel):
    """Combined multi-provider job discovery response."""

    scope: Literal["all", "india", "remote"] = "all"
    query: str | None = None
    page: int
    page_size: int
    total: int
    has_more: bool
    duplicates_removed: int = 0
    closed_filtered: int = 0
    queries_used: dict[str, list[str]] = Field(default_factory=dict)
    resume_id_used: str | None = None
    providers: list[ProviderStatusItem] = Field(default_factory=list)
    items: list[UnifiedJobRecord] = Field(default_factory=list)
    partial_failure: bool = False
    is_stale: bool = False
    stale_providers: list[str] = Field(default_factory=list)
    notice: str | None = None


class MatchDetailsResponse(BaseModel):
    """Detailed match breakdown for a unified or saved job."""

    qualified_id: str
    provider: str
    title: str
    company: str
    job_status: JobLifecycleStatus = "unknown"
    job_url: str | None = None
    application_url: str | None = None
    resume_id_used: str | None = None
    match: UnifiedJobMatchBreakdown | None = None
    scoring_weights: dict[str, float] = Field(
        default_factory=lambda: {
            "skills": 0.45,
            "role": 0.20,
            "experience": 0.15,
            "education": 0.05,
            "preferences": 0.15,
        }
    )
    message: str | None = None
