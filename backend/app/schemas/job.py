"""Job advert detail response schemas."""
from typing import Literal

from pydantic import BaseModel, ConfigDict


class JobDetailsOut(BaseModel):
    """One matched job's advert text plus its provenance.

    ``description_source`` and ``description_complete`` exist so a client can
    never present a provider excerpt as the complete advertisement.
    """

    model_config = ConfigDict(extra="forbid")

    external_id: str
    title: str
    company: str
    location: str
    url: str
    category: str | None = None
    contract_time: str | None = None
    description: str
    description_source: Literal["provider_details", "provider_excerpt"]
    description_complete: bool
    description_characters: int
    excerpt_truncated: bool
    provider_details_supported: bool
    fallback_reason: Literal[
        "provider_details_not_supported",
        "provider_details_unavailable",
        "provider_details_failed",
    ] | None = None
    cached: bool = False
