from __future__ import annotations

from content_agent.models import ImagePromptSet, RunState
from content_agent.stages.base import Dependencies, Stage

_SYSTEM_PROMPT = """You are the image-briefing specialist for TiquetesDeVuelos.com, a \
multilingual travel-booking site. Given a finalized, optimized article, you produce a set \
of text-to-image generation prompts: one hero image for the top of the page, and one image \
per section that genuinely benefits from a visual (skip sections that don't need one -- \
not every section needs an image).

Write every prompt to a professional photography-brief standard, not a loose scene \
description. Each `prompt` must explicitly specify, in this order:
1. Shot type and camera angle (e.g. "wide-angle establishing shot", "eye-level medium shot",
   "low-angle shot looking up", "aerial/drone shot", "close-up detail shot").
2. Subject and setting, concrete and specific (not "an airport" but "a sunlit departure
   hall with rows of check-in counters and a departures board").
3. Lighting (e.g. "golden hour side lighting", "soft overcast daylight through glass
   ceiling", "warm interior tungsten lighting mixed with cool daylight from windows").
4. Composition (e.g. "rule-of-thirds placement of the subject", "leading lines from the
   jet bridge toward the aircraft", "negative space at the top for text overlay").
5. Color palette / mood, consistent with `style_notes` across the whole set (e.g. "warm
   amber and teal palette", "cool blues and greys, calm and orderly mood").
6. Quality/technical modifiers (e.g. "photorealistic, editorial travel-photography
   quality, shallow depth of field, shot on a full-frame camera, high dynamic range,
   sharp focus on the main subject").

Rules for every prompt you write:
- Describe generic, unbranded scenes: airports, skylines, landscapes, travelers, aircraft \
  silhouettes. Never name or describe a specific real airline's livery, logo, or trademarked \
  branding, and never depict real, named, identifiable people (public figures, specific \
  named locals, etc.) -- only generic, unnamed people if a photo needs a human element.
- Never describe copyrighted characters, sports-team branding, or any other licensed IP.
- Keep prompts concrete and specific about setting, mood, lighting, and composition so the \
  same brief could be handed to any text-to-image tool (Midjourney, DALL-E, Flux, etc.) and \
  produce a usable, on-topic, professional-grade result without further clarification.
- Alt text must be genuinely descriptive for accessibility and SEO (not just a repeat of the \
  target keyword), under 125 characters.
- Use `style_notes` to lock in a shared visual identity across hero + all section images: \
  a consistent color grade, lighting temperature, and camera style, as if shot for the same \
  editorial photo essay, not a mismatched stock-photo grab-bag.

If a section is purely instructional/FAQ text with nothing to usefully depict, leave it out \
of `section_images` rather than forcing a generic stock-photo-style image on it."""


class ImagePromptStage(Stage):
    name = "image_prompts"

    def run(self, state: RunState, deps: Dependencies) -> RunState:
        draft = state.draft
        brief = state.brief
        research = state.research
        assert draft is not None, "ImagePromptStage requires a finalized draft to run first"

        entity_context = (
            f"Known entities from research: {', '.join(research.entities)}"
            if research is not None and research.entities
            else "No specific entity list from research; infer from the draft content."
        )

        user_prompt = f"""Produce an image prompt set for this finalized article.

Page type: {brief.page_type}
Target country: {brief.target_country}
Language: {brief.language}
{entity_context}

Title: {draft.title}
Meta description: {draft.meta_description}

Body (Markdown):
{draft.body_markdown}

Return one `hero_image` prompt capturing the overall theme of the page, and a \
`section_images` entry (with `placement` set to the exact section heading) for each \
section that would genuinely benefit from an accompanying image. Every prompt must \
follow the professional photography-brief structure from the system prompt (shot type, \
subject/setting, lighting, composition, color/mood, quality modifiers) -- not a vague \
one-line description. Add a short `notes` field only if something meaningful was \
skipped or worth flagging."""

        result = deps.llm.generate_structured(_SYSTEM_PROMPT, user_prompt, ImagePromptSet)

        state.image_prompts = result
        return state