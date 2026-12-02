"""
Tests for the multisite / batch audit feature added to:
  - app/web/service.py   (AuditService.build_batch)
  - app/web/routes.py    (POST /audits/batch)
  - app/storage/*        (batches table, batch_id/role/label columns)

These mock out the crawler and analyzers so the suite runs fully
offline -- no real HTTP requests, no Playwright browser launch.
Run with:  pytest tests/test_batch_audit.py -v
"""

import asyncio
import os
import tempfile

import pytest

from app.web.service import AuditService, SiteAuditOutcome
from app.reports.exporter import ExportResult


# ==========================================================
# Fixtures
# ==========================================================

@pytest.fixture
def service(tmp_path, monkeypatch):
    """
    A real AuditService, but pointed at a throwaway SQLite file so
    tests never touch data/database/seo_ai.db, and with
    build_report/export_report swapped for fast fakes.
    """

    svc = AuditService()

    # Point storage at a temp DB instead of the real one.
    db_path = str(tmp_path / "test_seo_ai.db")
    from app.storage.sqlite_storage import SQLiteStorage
    svc.storage = SQLiteStorage(db_path)
    svc.storage.initialize()
    svc.exporter.storage = svc.storage

    return svc


class FakePage:
    """Minimal stand-in for ParsedPage -- save_report only reads .title."""

    def __init__(self, title):
        self.title = title


class FakeReport:
    """
    Minimal stand-in for a real SEOAuditReport -- just enough
    attributes for storage.save_audit()/repository.save_report() to
    run against real SQLite: page.title, timestamp, overall_score/
    grade, analyzer_results (dict of objects with score/status/
    issues/recommendations), and metadata (dict).

    Deliberately does NOT have every field HTMLReportGenerator needs
    (e.g. .version, .summary, .statistics) -- this fake is for
    exercising the storage layer only, not full report rendering.
    """

    def __init__(self, url, score=88.5, grade="B"):
        self.url = url
        self.page = FakePage(title=f"Title for {url}")
        self.timestamp = "2026-07-13T00:00:00"
        self.overall_score = score
        self.overall_grade = grade
        self.analyzer_results = {}
        self.metadata = {}


# ==========================================================
# build_batch: happy path
# ==========================================================

def test_build_batch_tags_primary_and_competitors(service, monkeypatch):

    urls = [
        "https://ours.example.com",
        "https://competitor-a.example.com",
        "https://competitor-b.example.com",
    ]

    async def fake_build_report(url):
        return FakeReport(url)

    def fake_export_report(report, batch_id=None, role=None, label=None):
        return ExportResult(
            success=True,
            html_path=f"reports/html/{report.url}.html",
            pdf_path=f"reports/pdf/{report.url}.pdf",
            json_path=f"reports/json/{report.url}.json",
            audit_id=1,
        )

    monkeypatch.setattr(service, "build_report", fake_build_report)
    monkeypatch.setattr(service, "export_report", fake_export_report)

    result = asyncio.run(
        service.build_batch(
            urls=urls,
            primary_url="https://ours.example.com",
            labels={"https://ours.example.com": "Us"},
            batch_label="Q3 competitor check",
        )
    )

    assert result.batch_id is not None
    assert len(result.results) == 3

    by_url = {r.url: r for r in result.results}

    assert by_url["https://ours.example.com"].role == "primary"
    assert by_url["https://competitor-a.example.com"].role == "competitor"
    assert by_url["https://competitor-b.example.com"].role == "competitor"
    assert all(r.success for r in result.results)


def test_build_batch_without_primary_url_marks_all_competitor(service, monkeypatch):

    urls = ["https://a.example.com", "https://b.example.com"]

    async def fake_build_report(url):
        return FakeReport(url)

    def fake_export_report(report, batch_id=None, role=None, label=None):
        return ExportResult(success=True, audit_id=1)

    monkeypatch.setattr(service, "build_report", fake_build_report)
    monkeypatch.setattr(service, "export_report", fake_export_report)

    result = asyncio.run(service.build_batch(urls=urls))

    assert all(r.role == "competitor" for r in result.results)


# ==========================================================
# build_batch: partial failure -- one bad URL shouldn't sink the batch
# ==========================================================

def test_build_batch_one_failure_does_not_sink_others(service, monkeypatch):

    urls = ["https://good.example.com", "https://unreachable.example.com"]

    async def fake_build_report(url):
        if "unreachable" in url:
            raise ValueError(f"Failed to crawl '{url}'.")
        return FakeReport(url)

    def fake_export_report(report, batch_id=None, role=None, label=None):
        return ExportResult(success=True, audit_id=1)

    monkeypatch.setattr(service, "build_report", fake_build_report)
    monkeypatch.setattr(service, "export_report", fake_export_report)

    result = asyncio.run(service.build_batch(urls=urls))

    by_url = {r.url: r for r in result.results}

    assert by_url["https://good.example.com"].success is True
    assert by_url["https://unreachable.example.com"].success is False
    assert by_url["https://unreachable.example.com"].error


def test_build_batch_export_failure_is_reported(service, monkeypatch):

    urls = ["https://good.example.com"]

    async def fake_build_report(url):
        return FakeReport(url)

    def fake_export_report(report, batch_id=None, role=None, label=None):
        return ExportResult(success=False, errors=["disk full"])

    monkeypatch.setattr(service, "build_report", fake_build_report)
    monkeypatch.setattr(service, "export_report", fake_export_report)

    result = asyncio.run(service.build_batch(urls=urls))

    assert result.results[0].success is False
    assert "disk full" in result.results[0].error


# ==========================================================
# Storage: batch rows persist and are queryable
# ==========================================================

def test_batch_persists_and_lists_audits(service, monkeypatch):
    """
    Exercises the real storage layer (save_audit -> batches/audits
    tables) without going through full HTML/PDF report generation --
    that's a separate concern from the batch feature, needs a much
    more complete report object, and (being a shared, concurrently-
    called generator) isn't something a unit test should be driving.
    """

    urls = ["https://ours.example.com", "https://competitor.example.com"]

    async def fake_build_report(url):
        return FakeReport(url)

    def fake_export_report(report, batch_id=None, role=None, label=None):
        # Calls the REAL storage.save_audit so rows actually hit
        # SQLite, but skips HTML/PDF/JSON generation entirely.
        audit_id = service.storage.save_audit(
            report,
            batch_id=batch_id,
            role=role,
            label=label,
        )
        return ExportResult(success=True, audit_id=audit_id)

    monkeypatch.setattr(service, "build_report", fake_build_report)
    monkeypatch.setattr(service, "export_report", fake_export_report)

    result = asyncio.run(
        service.build_batch(
            urls=urls,
            primary_url="https://ours.example.com",
            batch_label="persistence check",
        )
    )

    batch_row = service.storage.get_batch(result.batch_id)
    assert batch_row is not None
    assert batch_row["label"] == "persistence check"

    audits = service.storage.list_batch_audits(result.batch_id)
    assert len(audits) == 2

    roles = {a["url"]: a["role"] for a in audits}
    assert roles["https://ours.example.com"] == "primary"
    assert roles["https://competitor.example.com"] == "competitor"


if __name__ == "__main__":
    import sys
    sys.exit(pytest.main([__file__, "-v"]))