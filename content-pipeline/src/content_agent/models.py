"""Typed data contracts passed between pipeline stages.

Every stage reads a subset of `RunState` and returns an updated `RunState`.
Nothing is passed between stages as free-form text or dicts -- if a stage's
output doesn't validate against these models, the pipeline fails loudly at
that stage instead of quietly corrupting whatever runs after it.
"""

from __future__ import annotations

from datetime import datetime, timezone
from enum import Enum
from typing import Dict, List, Optional

from pydantic import BaseModel, Field, field_validator


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class RunStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    AWAITING_APPROVAL = "awaiting_approval"
    FAILED = "failed"
    COMPLETED = "completed"
    REJECTED = "rejected"


# ---------------------------------------------------------------------------
# Input
# ---------------------------------------------------------------------------


class ContentBrief(BaseModel):
    """The initial request. This is the only model a human fills in by hand."""

    topic: str = Field(..., description="Working topic, e.g. 'Flights Buenos Aires to Lima'")
    target_keyword: str = Field(..., description="Primary SEO keyword to rank for")
    page_type: str = Field(
        ..., description="e.g. route_landing_page, destination_page, airport_guide, "
        "travel_blog, airline_page, faq, articulos, noticias, vuelos_baratos, "
        "consulta, conserje, contactanos, cuento, asistencia_de_viaje, blog, monaco"
    )
    target_country: str
    language: str = "es"
    business_goal: Optional[str] = Field(
        default=None, description="e.g. 'calls and bookings', 'informational trust-building'"
    )
    target_audience: Optional[str] = None
    notes: Optional[str] = None
    origin_iata: Optional[str] = Field(
        default=None,
        description="3-letter IATA code of the origin airport, e.g. 'BOG'. Only "
        "relevant for route-based pages. Deliberately explicit rather than "
        "parsed from `topic` -- guessing a code from free text risks querying "
        "the wrong route without any signal that it happened.",
    )
    destination_iata: Optional[str] = Field(
        default=None,
        description="3-letter IATA code of the destination airport, e.g. 'MEX'. "
        "Same rationale as origin_iata.",
    )
    content_format: str = Field(
        default="unstructured",
        description="'unstructured' for standard long-form articles, or 'structured' "
        "for data-dense, table-heavy route landing pages (mandatory modular "
        "layout enforced in outline/writer stages).",
    )

    @field_validator("content_format")
    @classmethod
    def _validate_content_format(cls, v: str) -> str:
        allowed = {"unstructured", "structured"}
        if v not in allowed:
            raise ValueError(f"content_format must be one of {allowed}, got {v!r}")
        return v

    @field_validator("origin_iata", "destination_iata")
    @classmethod
    def _validate_iata(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v.strip() == "":
            return None
        v = v.strip().upper()
        if len(v) != 3 or not v.isalpha():
            raise ValueError(f"IATA airport code must be exactly 3 letters, got {v!r}")
        return v


# ---------------------------------------------------------------------------
# Flight schedule data (real, API-sourced; deliberately narrow scope)
# ---------------------------------------------------------------------------


class DirectFlightObservation(BaseModel):
    """One real, nonstop flight leg confirmed by a live API query for a
    specific origin/destination IATA pair. Never synthesized or inferred --
    every field here traces back to an actual API response record."""

    airline_name: str
    airline_iata: Optional[str] = None
    flight_number: Optional[str] = None
    scheduled_departure: Optional[datetime] = None
    scheduled_arrival: Optional[datetime] = None
    duration_minutes: Optional[int] = Field(
        default=None, description="Computed from scheduled_departure/arrival, not API-reported directly"
    )


class FlightRouteFacts(BaseModel):
    """Result of a live flight-schedule lookup for one origin/destination
    pair. Deliberately narrow scope -- see flight_data/base.py for the full
    rationale: this only confirms NONSTOP flights actually observed in one
    query. It is not a complete route database and says nothing about
    connecting itineraries. `degraded_mode=True` means no confirmed data is
    available and every consuming stage must fall back to its normal
    hedge-based treatment of route/schedule claims, exactly as if this
    feature didn't exist."""

    origin_iata: str = ""
    destination_iata: str = ""
    direct_flights_confirmed: bool = Field(
        default=False, description="True only if at least one nonstop observation was found"
    )
    observations: List[DirectFlightObservation] = Field(default_factory=list)
    distinct_airlines: List[str] = Field(
        default_factory=list, description="Deduplicated airline names from `observations`"
    )
    fetched_at: datetime = Field(default_factory=_utcnow)
    source: str = Field(default="none", description="'aviationstack', or 'none' if degraded")
    degraded_mode: bool = Field(
        default=True,
        description="True if no route was given, no API key is configured, or the live "
        "fetch failed -- consuming stages must not treat anything here as verified.",
    )
    notes: Optional[str] = None


# ---------------------------------------------------------------------------
# Stage outputs
# ---------------------------------------------------------------------------


class SearchResult(BaseModel):
    title: str
    url: str
    snippet: str


class ResearchBrief(BaseModel):
    primary_keyword: str
    secondary_keywords: List[str] = Field(default_factory=list)
    search_intent: str = Field(..., description="informational | transactional | navigational | commercial")
    entities: List[str] = Field(default_factory=list, description="Airports, airlines, cities, currencies, etc.")
    competitor_summary: str = Field(..., description="What top-ranking pages currently cover")
    content_gaps: List[str] = Field(default_factory=list, description="What competitors are missing")
    notes: Optional[str] = None
    degraded_mode: bool = Field(
        default=False,
        description="True if this research was produced without live search data "
        "(no SearchAdapter configured yet) and should be treated as lower-confidence.",
    )


class OutlineSection(BaseModel):
    heading: str
    level: int = Field(..., ge=2, le=3, description="2 for H2, 3 for H3")
    key_points: List[str] = Field(default_factory=list)


class ContentOutline(BaseModel):
    title_options: List[str]
    chosen_title: str
    meta_description: str = Field(..., min_length=120, max_length=160)
    slug: str
    sections: List[OutlineSection]
    faqs: List[str] = Field(default_factory=list)
    cta_notes: Optional[str] = None


class Draft(BaseModel):
    title: str
    meta_description: str
    body_markdown: str
    word_count: int


class FactCheckIssue(BaseModel):
    claim: str = Field(..., description="The specific claim in the draft that's a concern")
    concern: str = Field(..., description="Why it's risky as written (unverifiable, overly specific, etc.)")
    fix_applied: str = Field(..., description="How the revised draft addresses it (hedged, generalized, removed)")


class FactCheckReport(BaseModel):
    issues: List[FactCheckIssue] = Field(
        default_factory=list, description="Risky claims found and how they were handled"
    )
    passed: bool = Field(
        ..., description="True if the revised draft contains no remaining unverifiable claims of concern"
    )
    degraded_mode: bool = Field(
        default=False,
        description="True if this check was performed without live search data to verify against, "
        "so 'passed' reflects internal consistency/caution only, not confirmed factual accuracy.",
    )


class FactCheckResult(BaseModel):
    report: FactCheckReport
    revised_draft: Draft = Field(..., description="Draft with risky claims hedged or corrected")


class OptimizationCheckItem(BaseModel):
    check: str = Field(..., description="Name of the specific check performed")
    passed: bool
    fix_applied: Optional[str] = Field(default=None, description="What was changed to make it pass, if anything")


class OptimizationReport(BaseModel):
    seo_checks: List[OptimizationCheckItem] = Field(default_factory=list)
    geo_checks: List[OptimizationCheckItem] = Field(
        default_factory=list,
        description="Generative-engine-optimization checks: clear extractable answers, "
        "structured facts, quotable definitions for AI answer engines",
    )
    aeo_checks: List[OptimizationCheckItem] = Field(
        default_factory=list,
        description="Answer-engine-optimization checks: featured-snippet/voice-search "
        "friendly direct answers and FAQ formatting",
    )
    summary: Optional[str] = None


class OptimizationResult(BaseModel):
    report: OptimizationReport
    revised_draft: Draft = Field(..., description="Draft with optimization fixes applied")


class ImagePrompt(BaseModel):
    placement: str = Field(
        ..., description="Where this image is used: 'hero' for the top-of-page image, "
        "or the exact section heading it illustrates"
    )
    prompt: str = Field(..., description="Detailed text-to-image generation prompt")
    alt_text: str = Field(..., min_length=1, max_length=125, description="SEO/accessibility alt text")
    style_notes: Optional[str] = Field(
        default=None, description="Consistency notes: color palette, mood, framing, to keep images cohesive"
    )


class ImagePromptSet(BaseModel):
    hero_image: ImagePrompt
    section_images: List[ImagePrompt] = Field(default_factory=list)
    notes: Optional[str] = Field(
        default=None, description="Any caveats, e.g. sections skipped because a generic hero already covers them"
    )


class InternalLinkSuggestion(BaseModel):
    anchor_text: str = Field(..., description="Exact link text to insert into the body")
    placement: str = Field(..., description="Section heading where the link should be inserted")
    target_topic: str = Field(..., description="What page this should link to, e.g. 'Lima airport guide'")
    suggested_slug: Optional[str] = Field(
        default=None, description="Best-guess slug for the target page, NOT a confirmed real URL"
    )


class InternalLinkingResult(BaseModel):
    suggestions: List[InternalLinkSuggestion] = Field(default_factory=list)
    notes: Optional[str] = None
    degraded_mode: bool = Field(
        default=True,
        description="True because no SiteAdapter exists yet to confirm target pages actually exist -- "
        "these are best-guess suggestions, not verified real internal links.",
    )


class SchemaMarkup(BaseModel):
    schema_types: List[str] = Field(..., description="Schema.org types included, e.g. ['Article', 'FAQPage']")
    json_ld: str = Field(..., description="Complete JSON-LD script content, valid JSON")


class InternalLinkingSchemaResult(BaseModel):
    internal_linking: InternalLinkingResult
    schema_markup: SchemaMarkup
    revised_draft: Draft = Field(..., description="Draft with internal-link markdown links inserted")


# ---------------------------------------------------------------------------
# New stage outputs (Competitor Analysis, EEAT, QA, Humanizer)
# ---------------------------------------------------------------------------

class CompetitorAnalysis(BaseModel):
    common_patterns: List[str] = Field(default_factory=list, description="What all competitors cover")
    unique_selling_points: List[Dict[str, str]] = Field(
        default_factory=list,
        description="What makes each stand out (dict with 'url' and 'usp')"
    )
    content_gaps: List[str] = Field(default_factory=list, description="What's missing that we could cover")
    structural_patterns: List[str] = Field(
        default_factory=list,
        description="Heading hierarchies, FAQ usage, etc."
    )
    key_entities: List[str] = Field(default_factory=list, description="Key entities mentioned by competitors")
    differentiation_strategy: str = Field(..., description="Recommended differentiation strategy")
    degraded_mode: bool = Field(
        default=False,
        description="True if no live competitor data available (e.g., search API missing or fetch failures)"
    )
    notes: Optional[str] = None


class EEATReport(BaseModel):
    experience_signals: List[str] = Field(default_factory=list, description="First-hand knowledge signals found")
    expertise_signals: List[str] = Field(default_factory=list, description="Expertise signals found")
    authority_signals: List[str] = Field(default_factory=list, description="Authority signals found")
    trustworthiness_signals: List[str] = Field(default_factory=list, description="Trustworthiness signals found")
    missing_signals: List[str] = Field(default_factory=list, description="Signals that should be added")
    revised_draft: Optional[Draft] = Field(
        default=None,
        description="Draft with EEAT improvements applied (if any)"
    )
    notes: Optional[str] = None


class QAReport(BaseModel):
    issues_found: List[Dict[str, str]] = Field(
        default_factory=list,
        description="List of issues found, each with 'issue' and 'fix_applied'"
    )
    passed: bool = Field(..., description="True if all QA checks passed")
    revised_draft: Draft = Field(..., description="Draft with all QA fixes applied")
    notes: Optional[str] = None


class HumanizedResult(BaseModel):
    changes_summary: str = Field(..., description="Brief summary of what was changed to humanize the text.")
    revised_draft: Draft = Field(..., description="The fully humanized draft.")


# ---------------------------------------------------------------------------
# Orchestration bookkeeping
# ---------------------------------------------------------------------------


class ApprovalRecord(BaseModel):
    stage: str
    decision: str  # "approved" | "rejected"
    notes: Optional[str] = None
    timestamp: datetime = Field(default_factory=_utcnow)


class StageLog(BaseModel):
    stage: str
    status: str  # "success" | "failed"
    timestamp: datetime = Field(default_factory=_utcnow)
    error: Optional[str] = None


class RunState(BaseModel):
    run_id: str
    status: RunStatus = RunStatus.PENDING
    current_stage_index: int = 0

    brief: ContentBrief
    research: Optional[ResearchBrief] = None
    flight_route_facts: Optional[FlightRouteFacts] = None
    outline: Optional[ContentOutline] = None
    draft: Optional[Draft] = None
    fact_check: Optional[FactCheckReport] = None
    optimization: Optional[OptimizationReport] = None
    image_prompts: Optional[ImagePromptSet] = None
    internal_linking: Optional[InternalLinkingResult] = None
    schema_markup: Optional[SchemaMarkup] = None

    # New fields for extended pipeline
    competitor_analysis: Optional[CompetitorAnalysis] = None
    eeat: Optional[EEATReport] = None
    qa: Optional[QAReport] = None
    humanized: Optional[HumanizedResult] = None

    approvals: Dict[str, ApprovalRecord] = Field(default_factory=dict)
    history: List[StageLog] = Field(default_factory=list)

    created_at: datetime = Field(default_factory=_utcnow)
    updated_at: datetime = Field(default_factory=_utcnow)