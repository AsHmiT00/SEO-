from __future__ import annotations

import json
from typing import Optional

import typer
from rich.console import Console
from rich.panel import Panel

from content_agent.models import ContentBrief, RunStatus
from content_agent.pipeline_factory import build_pipeline

app = typer.Typer(help="TiquetesDeVuelos.com AI content generation pipeline")
console = Console()


def _print_state(state) -> None:
    console.print(
        Panel.fit(
            f"[bold]run_id[/bold]: {state.run_id}\n"
            f"[bold]status[/bold]: {state.status.value}\n"
            f"[bold]stage[/bold]: "
            f"{state.current_stage_index} "
            f"({state.history[-1].stage if state.history else 'not started'})",
            title="Run state",
        )
    )
    if state.status == RunStatus.AWAITING_APPROVAL:
        console.print(
            "[yellow]This run is paused for human approval.[/yellow] "
            f"Review it, then run:\n"
            f"  content-agent approve {state.run_id}\n"
            f"  content-agent reject {state.run_id} --notes \"...\"\n"
        )
        if state.outline:
            console.print(Panel.fit(state.outline.model_dump_json(indent=2), title="Outline pending approval"))
    elif state.status == RunStatus.FAILED:
        last_error = state.history[-1].error if state.history else "unknown error"
        console.print(f"[red]Run failed:[/red] {last_error}")
        console.print(f"Fix the underlying issue (e.g. API key, rate limit), then run:\n  content-agent resume {state.run_id}")
    elif state.status == RunStatus.COMPLETED:
        console.print("[green]Run completed.[/green]")
        if state.fact_check:
            fc = state.fact_check
            mode = "[yellow]degraded -- no live source data to verify against[/yellow]" if fc.degraded_mode else "verified against live search context"
            console.print(
                Panel.fit(
                    f"passed: {fc.passed}  ({mode})\nissues flagged/fixed: {len(fc.issues)}",
                    title="Fact-check report",
                )
            )
        if state.optimization:
            opt = state.optimization
            n_fail = sum(
                1
                for group in (opt.seo_checks, opt.geo_checks, opt.aeo_checks)
                for item in group
                if not item.passed
            )
            console.print(
                Panel.fit(
                    f"SEO checks: {len(opt.seo_checks)}  GEO checks: {len(opt.geo_checks)}  "
                    f"AEO checks: {len(opt.aeo_checks)}  (fixed: {n_fail})\n{opt.summary or ''}",
                    title="Optimization report",
                )
            )
        # --- Competitor Analysis ---
        if state.competitor_analysis:
            ca = state.competitor_analysis
            mode = "[yellow]degraded -- no competitor data available[/yellow]" if ca.degraded_mode else "verified from live competitor pages"
            console.print(
                Panel.fit(
                    f"competitors analyzed: {len(ca.common_patterns)} patterns identified ({mode})",
                    title="Competitor analysis",
                )
            )

        # --- EEAT ---
        if state.eeat:
            eeat = state.eeat
            console.print(
                Panel.fit(
                    f"signals found: {len(eeat.experience_signals)+len(eeat.expertise_signals)+len(eeat.authority_signals)+len(eeat.trustworthiness_signals)}",
                    title="EEAT signals",
                )
            )

        # --- Humanizer ---
        if state.humanized:
            console.print(
                Panel.fit(
                    f"changes: {state.humanized.changes_summary}",
                    title="Humanizer",
                )
            )

        # --- QA ---
        if state.qa:
            qa = state.qa
            console.print(
                Panel.fit(
                    f"{'✅' if qa.passed else '❌'} QA {'passed' if qa.passed else 'failed'}  ({len(qa.issues_found)} issues fixed)",
                    title="QA report",
                )
            )

        if state.image_prompts:
            ip = state.image_prompts
            console.print(
                Panel.fit(
                    f"hero: {ip.hero_image.placement}\n"
                    f"section images: {len(ip.section_images)}\n"
                    + (f"notes: {ip.notes}" if ip.notes else ""),
                    title="Image prompts",
                )
            )
        if state.internal_linking:
            il = state.internal_linking
            mode = "[yellow]best-guess, no sitemap to verify[/yellow]" if il.degraded_mode else "verified"
            console.print(
                Panel.fit(
                    f"suggestions: {len(il.suggestions)}  ({mode})",
                    title="Internal linking",
                )
            )
        if state.schema_markup:
            sm = state.schema_markup
            console.print(
                Panel.fit(f"types: {', '.join(sm.schema_types)}", title="Schema markup")
            )
        if state.draft:
            console.print(Panel.fit(state.draft.body_markdown[:2000] + ("..." if len(state.draft.body_markdown) > 2000 else ""), title=state.draft.title))


@app.command()
def run(
    topic: str = typer.Option(..., help="Working topic, e.g. 'Flights Buenos Aires to Lima'"),
    keyword: str = typer.Option(..., help="Primary target SEO keyword"),
    page_type: str = typer.Option(..., help="route_landing_page | destination_page | airport_guide | travel_blog | airline_page | faq"),
    country: str = typer.Option(..., help="Target country"),
    language: str = typer.Option("es", help="Content language, e.g. es, en, pt"),
    business_goal: Optional[str] = typer.Option(None),
    audience: Optional[str] = typer.Option(None),
):
    """Start a new content generation run."""
    brief = ContentBrief(
        topic=topic,
        target_keyword=keyword,
        page_type=page_type,
        target_country=country,
        language=language,
        business_goal=business_goal,
        target_audience=audience,
    )
    pipeline = build_pipeline()
    state = pipeline.start(brief)
    _print_state(state)


@app.command()
def resume(run_id: str):
    """Resume a run -- retries the failed stage (if any) or continues past
    an approval gate that's already been approved."""
    pipeline = build_pipeline()
    state = pipeline.resume(run_id)
    _print_state(state)


@app.command()
def approve(run_id: str, notes: Optional[str] = typer.Option(None)):
    """Approve the current gate and continue the pipeline."""
    pipeline = build_pipeline()
    state = pipeline.approve(run_id, notes=notes)
    _print_state(state)


@app.command()
def reject(run_id: str, notes: Optional[str] = typer.Option(None, help="Why it was rejected")):
    """Reject the current gate. Halts the run."""
    pipeline = build_pipeline()
    state = pipeline.reject(run_id, notes=notes)
    _print_state(state)


@app.command()
def status(run_id: str):
    """Show the current state of a run."""
    pipeline = build_pipeline()
    state = pipeline.checkpoints.load(run_id)
    _print_state(state)


@app.command()
def list_runs():
    """List all known run IDs and their status."""
    pipeline = build_pipeline()
    for rid in pipeline.checkpoints.list_run_ids():
        state = pipeline.checkpoints.load(rid)
        console.print(f"{rid}  [bold]{state.status.value}[/bold]  {state.brief.topic}")


if __name__ == "__main__":
    app()