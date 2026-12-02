from app.reports.audit_report import (
    SEOAuditReport,
    ReportSummary,
    ReportStatistics
)

report = SEOAuditReport(

    url="https://example.com",

    timestamp="2026-07-08"

)

print(report)