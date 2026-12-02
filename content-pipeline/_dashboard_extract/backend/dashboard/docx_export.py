"""Turns a finished RunState into a downloadable, formatted .docx.

Deliberately dependency-light: one function in, one BytesIO out. No disk
writes here -- the API layer decides whether to stream it, save it, or
both. Markdown parsing is intentionally narrow (headings, bullet/numbered
lists, bold) because that's the actual surface the pipeline's stages
produce; a general-purpose markdown-to-docx converter would be a lot more
code for formatting the drafts never use.
"""

from __future__ import annotations

import io
import re
from typing import Optional

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, RGBColor

from content_agent.models import RunState

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")

_HEADING_STYLE_BY_LEVEL = {1: "Heading 1", 2: "Heading 2", 3: "Heading 3"}


def _add_runs_with_bold(paragraph, text: str) -> None:
    """Splits `text` on **bold** markers and appends runs accordingly."""
    pos = 0
    for match in _BOLD_RE.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos:match.start()])
        bold_run = paragraph.add_run(match.group(1))
        bold_run.bold = True
        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


def _render_markdown_body(document: Document, body_markdown: str) -> None:
    lines = body_markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        heading_match = re.match(r"^(#{1,3})\s+(.*)$", stripped)
        if heading_match:
            level = len(heading_match.group(1))
            text = heading_match.group(2).strip()
            document.add_heading(text, level=level)
            i += 1
            continue

        if re.match(r"^[-*]\s+", stripped):
            while i < len(lines) and re.match(r"^[-*]\s+", lines[i].strip()):
                item_text = re.sub(r"^[-*]\s+", "", lines[i].strip())
                p = document.add_paragraph(style="List Bullet")
                _add_runs_with_bold(p, item_text)
                i += 1
            continue

        if re.match(r"^\d+[.)]\s+", stripped):
            while i < len(lines) and re.match(r"^\d+[.)]\s+", lines[i].strip()):
                item_text = re.sub(r"^\d+[.)]\s+", "", lines[i].strip())
                p = document.add_paragraph(style="List Number")
                _add_runs_with_bold(p, item_text)
                i += 1
            continue

        # Plain paragraph -- accumulate wrapped lines until a blank line
        # or a new block starts, so soft-wrapped markdown doesn't turn
        # into one Word paragraph per source line.
        buf = [stripped]
        i += 1
        while i < len(lines) and lines[i].strip() and not re.match(
            r"^(#{1,3}\s|[-*]\s|\d+[.)]\s)", lines[i].strip()
        ):
            buf.append(lines[i].strip())
            i += 1
        p = document.add_paragraph()
        _add_runs_with_bold(p, " ".join(buf))


def _add_meta_table(document: Document, state: RunState) -> None:
    brief = state.brief
    draft = _final_draft(state)
    rows = [
        ("Target keyword", brief.target_keyword),
        ("Page type", brief.page_type),
        ("Target country", brief.target_country),
        ("Language", brief.language),
        ("Meta description", draft.meta_description if draft else ""),
    ]
    table = document.add_table(rows=0, cols=2)
    table.style = "Light Grid Accent 1"
    for label, value in rows:
        row = table.add_row().cells
        row[0].text = label
        row[1].text = value or "—"
        row[0].paragraphs[0].runs[0].bold = True


def _final_draft(state: RunState):
    """The most-processed draft available: QA > Humanizer > raw Draft."""
    if state.qa is not None:
        return state.qa.revised_draft
    if state.humanized is not None:
        return state.humanized.revised_draft
    return state.draft


def export_run_to_docx(state: RunState) -> Optional[io.BytesIO]:
    """Renders the run's final draft as a .docx in memory. Returns None if
    the run hasn't produced a draft yet."""
    draft = _final_draft(state)
    if draft is None:
        return None

    document = Document()
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(11)

    title_p = document.add_heading(draft.title, level=0)
    title_p.alignment = WD_ALIGN_PARAGRAPH.LEFT

    subtitle = document.add_paragraph()
    subtitle_run = subtitle.add_run(
        f"{state.brief.topic} \u2014 {state.brief.target_country} \u00b7 {state.brief.language}"
    )
    subtitle_run.italic = True
    subtitle_run.font.color.rgb = RGBColor(0x60, 0x60, 0x60)

    document.add_paragraph()  # spacer
    _add_meta_table(document, state)
    document.add_paragraph()  # spacer

    _render_markdown_body(document, draft.body_markdown)

    if state.internal_linking and state.internal_linking.suggestions:
        document.add_heading("Suggested internal links", level=2)
        note = document.add_paragraph()
        note.add_run(
            "Best-guess suggestions -- not yet verified against a live sitemap."
        ).italic = True
        for s in state.internal_linking.suggestions:
            p = document.add_paragraph(style="List Bullet")
            _add_runs_with_bold(
                p, f'"{s.anchor_text}" -> {s.target_topic} (near "{s.placement}")'
            )

    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer


def suggested_filename(state: RunState) -> str:
    draft = _final_draft(state)
    slug = None
    if state.outline is not None:
        slug = state.outline.slug
    base = slug or state.brief.target_keyword.replace(" ", "-").lower()
    base = re.sub(r"[^a-z0-9-]", "", base) or state.run_id
    return f"{base}.docx"
