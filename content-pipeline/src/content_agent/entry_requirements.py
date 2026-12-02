"""Authoritative entry/visa requirement facts for known destination countries.

Why this exists: visa/entry requirements have been observed to come back
WRONG from the LLM in a way that hedging language cannot fix -- fact-check
and QA can soften an uncertain claim, but they can't detect that a claim is
flatly inverted (e.g. "a visa is required" when the true fact is "no visa
is required"). Across several runs on the same real-world fact (Colombia
citizens entering Mexico), the pipeline has produced the correct answer in
some runs and a confidently wrong, self-consistent, plausible-sounding
answer in others. That inconsistency is the real signal: this fact is not
safe to leave to the model's memory, however it's hedged.

This module is a small, deliberately manual reference. Update it when you
have a genuine, verified change to a real entry requirement -- do not let
a stage auto-populate it from a live search result or the LLM itself,
since that reintroduces the exact problem this module exists to avoid.

Keyed by destination country as it appears in `ContentBrief.target_country`
(the site's traveler base is assumed to be Colombian, matching
TiquetesDeVuelos.com's actual audience; extend with an origin key if that
assumption ever needs to change).
"""

from __future__ import annotations

from typing import Optional

# Last verified: 2026-07-17. Review periodically -- this is exactly the
# kind of fact that changes, so "authoritative" means "verified as of the
# date above," not "permanent."
ENTRY_REQUIREMENTS: dict[str, str] = {
    "Mexico": (
        "VERIFIED FACT (do not contradict this): Colombian citizens do NOT "
        "need a visa to enter Mexico for tourism, business, or transit stays "
        "up to 180 days -- only a valid passport and the FMM (Forma "
        "Migratoria Múltiple / Multiple Immigration Form) are required. "
        "Since April 2022, Mexico has also required an online "
        "pre-registration step for Colombian travelers (sometimes referred "
        "to as electronic pre-registration) -- mention this may apply, but "
        "do not state a visa is required. If discussing exemptions or "
        "special cases, do not invent a specific date or a specific list of "
        "exempting third-country visas unless it is given to you elsewhere "
        "in this prompt."
    ),
}


def get_entry_requirement_note(target_country: str) -> Optional[str]:
    """Returns an authoritative ground-truth note for the given destination
    country if one exists, or None if this destination isn't covered yet
    (in which case stages fall back to their normal hedge-and-caution
    behavior for entry/visa claims)."""
    return ENTRY_REQUIREMENTS.get(target_country.strip())