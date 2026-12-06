"""FounderProfile — a person, stored independently of any venture.

Why separate from the venture? A person can be on several ventures, or on
none yet (a future co-founder candidate). Ventures reference people by `id`.
See docs/decisions/0001-people-separate-from-ventures.md.
"""

from __future__ import annotations

from pydantic import field_validator

from .common import Claim, Sourced, StrictModel, validate_period, validate_slug


class Role(Sourced):
    """A job or position, e.g. 'Co-Founder & CEO at Akro'."""

    organisation: str
    title: str
    start: str | None = None   # period format, e.g. 2024-03
    end: str | None = None     # None + current=True means ongoing
    current: bool = False
    description: str | None = None

    @field_validator("start", "end")
    @classmethod
    def _check_period(cls, v: str | None) -> str | None:
        return validate_period(v)


class Education(Sourced):
    institution: str
    qualification: str | None = None
    year: int | None = None


class FounderProfile(StrictModel):
    id: str
    name: str
    headline: str | None = None
    roles: list[Role] = []
    education: list[Education] = []
    skills_claimed: list[Claim] = []
    links: list[str] = []
    notes: str | None = None

    @field_validator("id")
    @classmethod
    def _check_id(cls, v: str) -> str:
        return validate_slug(v)
