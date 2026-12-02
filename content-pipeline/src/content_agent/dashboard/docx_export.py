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
from docx.opc.constants import RELATIONSHIP_TYPE
from docx.oxml.ns import qn
from docx.oxml.shared import OxmlElement
from docx.shared import Pt, RGBColor

from content_agent.models import RunState

_BOLD_RE = re.compile(r"\*\*(.+?)\*\*")

_HEADING_STYLE_BY_LEVEL = {1: "Heading 1", 2: "Heading 2", 3: "Heading 3"}

# Recognizes EITHER a markdown link [text](url) OR a **bold** span, so a
# single pass through a line's text can render both as real formatting --
# a markdown link becomes an actual clickable Word hyperlink, not visible
# bracket/paren text, which is what every prior version of this file
# produced (links were always just text, never clickable).
_INLINE_RE = re.compile(
    r'\[([^\]]+)\]\((https?://[^\s)]+|/[^\s)]+)\)'
    r'|\*\*(.+?)\*\*'
)

# Raw HTML that stages upstream sometimes bake directly into body_markdown
# (forms, <a href> tags). Word has no representation for a <form>, so it's
# stripped; a raw <a href="url">text</a> gets converted into a markdown
# link first so the same renderer below turns it into a real hyperlink.
_HTML_ANCHOR_RE = re.compile(r'<a\s+[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.IGNORECASE | re.DOTALL)
_HTML_COMMENT_RE = re.compile(r'<!--.*?-->', re.DOTALL)
_HTML_TAG_RE = re.compile(r'<[^>]+>')


def _normalize_raw_html(text: str) -> str:
    """Converts raw <a href> tags into markdown links (so they render as
    real hyperlinks below) and strips any other raw HTML (forms, buttons,
    inputs, comments) that has no meaningful Word representation."""
    text = _HTML_ANCHOR_RE.sub(lambda m: f"[{m.group(2)}]({m.group(1)})", text)
    text = _HTML_COMMENT_RE.sub("", text)
    text = _HTML_TAG_RE.sub("", text)
    return text


def _add_hyperlink(paragraph, url: str, text: str, bold: bool = False):
    """Adds a genuine, clickable Word hyperlink to `paragraph`. python-docx
    has no high-level API for this -- it requires building the OOXML
    relationship and run manually. Styled as a standard blue/underlined
    link so it's visually recognizable as clickable in Word."""
    part = paragraph.part
    r_id = part.relate_to(url, RELATIONSHIP_TYPE.HYPERLINK, is_external=True)

    hyperlink = OxmlElement("w:hyperlink")
    hyperlink.set(qn("r:id"), r_id)

    new_run = OxmlElement("w:r")
    rpr = OxmlElement("w:rPr")

    color = OxmlElement("w:color")
    color.set(qn("w:val"), "0563C1")
    rpr.append(color)

    underline = OxmlElement("w:u")
    underline.set(qn("w:val"), "single")
    rpr.append(underline)

    if bold:
        b = OxmlElement("w:b")
        rpr.append(b)

    new_run.append(rpr)
    text_elem = OxmlElement("w:t")
    text_elem.text = text
    new_run.append(text_elem)
    hyperlink.append(new_run)
    paragraph._p.append(hyperlink)
    return hyperlink


def _add_inline_runs(paragraph, text: str) -> None:
    """Splits `text` on markdown links and **bold** markers, rendering
    links as real clickable hyperlinks and bold spans as bold runs."""
    pos = 0
    for match in _INLINE_RE.finditer(text):
        if match.start() > pos:
            paragraph.add_run(text[pos:match.start()])

        if match.group(1) is not None:
            link_text, url = match.group(1), match.group(2)
            bold = False
            inner_bold = re.match(r"^\*\*(.+)\*\*$", link_text)
            if inner_bold:
                link_text = inner_bold.group(1)
                bold = True
            _add_hyperlink(paragraph, url, link_text, bold=bold)
        else:
            bold_run = paragraph.add_run(match.group(3))
            bold_run.bold = True

        pos = match.end()
    if pos < len(text):
        paragraph.add_run(text[pos:])


# Kept as an alias since other modules/call-sites may still reference the
# old name -- behavior is now a superset (bold + real hyperlinks).
_add_runs_with_bold = _add_inline_runs


_TABLE_ROW_RE = re.compile(r"^\|.*\|\s*$")
# A separator row like "|---|:---:|---|" or "| --- | --- |"
_TABLE_SEP_RE = re.compile(r"^\|(\s*:?-+:?\s*\|)+\s*$")


def _split_table_row(line: str) -> list[str]:
    """Splits a `| a | b | c |` row into cell strings, dropping the
    leading/trailing empty cells produced by the outer pipes."""
    cells = line.strip().split("|")
    if cells and cells[0].strip() == "":
        cells = cells[1:]
    if cells and cells[-1].strip() == "":
        cells = cells[:-1]
    return [c.strip() for c in cells]


def _add_markdown_table(document: Document, header: list[str], rows: list[list[str]]) -> None:
    table = document.add_table(rows=0, cols=len(header))
    table.style = "Light Grid Accent 1"

    header_cells = table.add_row().cells
    for idx, text in enumerate(header):
        if idx >= len(header_cells):
            break
        p = header_cells[idx].paragraphs[0]
        run = p.add_run(text)
        run.bold = True

    for row in rows:
        cells = table.add_row().cells
        for idx, text in enumerate(row):
            if idx >= len(cells):
                break
            _add_inline_runs(cells[idx].paragraphs[0], text)


def _render_markdown_body(document: Document, body_markdown: str) -> None:
    body_markdown = _normalize_raw_html(body_markdown)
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

        # Markdown table: a "| a | b |" header row immediately followed by
        # a "|---|---|" separator row. Structured-format runs (route
        # figures, airline comparisons, monthly calendars) rely on tables
        # rendering as real Word tables, not raw pipe-delimited text.
        if (
            _TABLE_ROW_RE.match(stripped)
            and i + 1 < len(lines)
            and _TABLE_SEP_RE.match(lines[i + 1].strip())
        ):
            header = _split_table_row(stripped)
            i += 2  # skip header + separator rows
            rows = []
            while i < len(lines) and _TABLE_ROW_RE.match(lines[i].strip()):
                rows.append(_split_table_row(lines[i].strip()))
                i += 1
            _add_markdown_table(document, header, rows)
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
        if state.internal_linking.degraded_mode:
            note_text = "Best-guess suggestions -- not verified against a live sitemap."
        else:
            note_text = "Verified against the site's current live sitemap and confirmed live."
        note.add_run(note_text).italic = True
        for s in state.internal_linking.suggestions:
            p = document.add_paragraph(style="List Bullet")
            _add_runs_with_bold(
                p, f'"{s.anchor_text}" -> {s.target_topic} (near "{s.placement}") -- {s.suggested_slug}'
            )
        if state.internal_linking.notes:
            notes_p = document.add_paragraph()
            notes_p.add_run(f"Notes: {state.internal_linking.notes}").italic = True

    _add_image_prompts_section(document, state)
    _add_schema_markup_section(document, state)
    _add_pipeline_summary_section(document, state)

    buffer = io.BytesIO()
    document.save(buffer)
    buffer.seek(0)
    return buffer


def _add_image_prompts_section(document: Document, state: RunState) -> None:
    prompts = state.image_prompts
    if prompts is None:
        return

    document.add_heading("Image prompts", level=2)

    document.add_heading("Hero image", level=3)
    hero = prompts.hero_image
    p = document.add_paragraph()
    p.add_run("Prompt: ").bold = True
    p.add_run(hero.prompt)
    p2 = document.add_paragraph()
    p2.add_run("Alt text: ").bold = True
    p2.add_run(hero.alt_text)
    if hero.style_notes:
        p3 = document.add_paragraph()
        p3.add_run("Style notes: ").bold = True
        p3.add_run(hero.style_notes)

    if prompts.section_images:
        document.add_heading("Section images", level=3)
        for img in prompts.section_images:
            p = document.add_paragraph(style="List Bullet")
            p.add_run(f"Placement: {img.placement}").bold = True
            body_p = document.add_paragraph()
            body_p.add_run("Prompt: ").bold = True
            body_p.add_run(img.prompt)
            alt_p = document.add_paragraph()
            alt_p.add_run("Alt text: ").bold = True
            alt_p.add_run(img.alt_text)
            if img.style_notes:
                style_p = document.add_paragraph()
                style_p.add_run("Style notes: ").bold = True
                style_p.add_run(img.style_notes)

    if prompts.notes:
        notes_p = document.add_paragraph()
        notes_p.add_run(f"Notes: {prompts.notes}").italic = True


def _add_schema_markup_section(document: Document, state: RunState) -> None:
    schema = state.schema_markup
    if schema is None:
        return

    document.add_heading("Schema markup (JSON-LD)", level=2)
    types_p = document.add_paragraph()
    types_p.add_run("Schema types: ").bold = True
    types_p.add_run(", ".join(schema.schema_types))

    code_p = document.add_paragraph()
    code_run = code_p.add_run(schema.json_ld)
    code_run.font.name = "Consolas"
    code_run.font.size = Pt(9)


def _add_pipeline_summary_section(document: Document, state: RunState) -> None:
    """A compact editorial audit trail: what each QA-style stage found, so a
    human reviewer can see the full picture without digging into the raw
    RunState JSON."""
    has_any = any([
        state.research, state.competitor_analysis, state.fact_check,
        state.optimization, state.eeat, state.qa,
    ])
    if not has_any:
        return

    document.add_heading("Pipeline QA summary", level=2)

    if state.research:
        p = document.add_paragraph(style="List Bullet")
        mode = "degraded (no live search data)" if state.research.degraded_mode else "live data"
        p.add_run(f"Research ({mode}): primary keyword \"{state.research.primary_keyword}\", "
                   f"intent: {state.research.search_intent}").bold = False

    if state.competitor_analysis:
        p = document.add_paragraph(style="List Bullet")
        mode = "degraded" if state.competitor_analysis.degraded_mode else "live competitor scrape"
        p.add_run(f"Competitor analysis ({mode}): {state.competitor_analysis.differentiation_strategy}")

    if state.fact_check:
        p = document.add_paragraph(style="List Bullet")
        mode = "degraded, no live verification" if state.fact_check.degraded_mode else "verified"
        p.add_run(f"Fact-check ({mode}): passed={state.fact_check.passed}, "
                   f"{len(state.fact_check.issues)} issue(s) hedged/fixed")
        for issue in state.fact_check.issues:
            sub = document.add_paragraph(style="List Bullet 2")
            sub.add_run(f"{issue.claim} -> {issue.fix_applied}")

    if state.optimization:
        p = document.add_paragraph(style="List Bullet")
        p.add_run(f"Optimization: {state.optimization.summary or 'SEO/GEO/AEO checklists applied'}")

    if state.eeat:
        p = document.add_paragraph(style="List Bullet")
        p.add_run(f"EEAT review: {len(state.eeat.missing_signals)} signal(s) flagged as missing")
        if state.eeat.missing_signals:
            for sig in state.eeat.missing_signals:
                sub = document.add_paragraph(style="List Bullet 2")
                sub.add_run(sig)

    if state.qa:
        p = document.add_paragraph(style="List Bullet")
        p.add_run(f"Final QA: passed={state.qa.passed}, {len(state.qa.issues_found)} issue(s) fixed")
        for issue in state.qa.issues_found:
            sub = document.add_paragraph(style="List Bullet 2")
            sub.add_run(f"{issue.get('issue', '')} -> {issue.get('fix_applied', '')}")


def suggested_filename(state: RunState) -> str:
    draft = _final_draft(state)
    slug = None
    if state.outline is not None:
        slug = state.outline.slug
    base = slug or state.brief.target_keyword.replace(" ", "-").lower()
    base = re.sub(r"[^a-z0-9-]", "", base) or state.run_id
    return f"{base}.docx"