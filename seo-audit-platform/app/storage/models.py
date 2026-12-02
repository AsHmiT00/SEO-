"""
Module: models.py

Purpose:
Database models for the storage layer.
"""

from dataclasses import dataclass
from typing import Optional


# ==========================================================
# Audit Record
# ==========================================================

@dataclass
class AuditRecord:

    id: Optional[int] = None

    url: str = ""

    title: str = ""

    timestamp: str = ""

    overall_score: float = 0.0

    overall_grade: str = ""

    health: str = ""

    html_path: str = ""

    pdf_path: str = ""

    created_at: str = ""


# ==========================================================
# Analyzer Record
# ==========================================================

@dataclass
class AnalyzerRecord:

    id: Optional[int] = None

    audit_id: int = 0

    analyzer: str = ""

    score: float = 0.0

    status: str = ""

    issues: str = ""

    recommendations: str = ""


# ==========================================================
# Metadata Record
# ==========================================================

@dataclass
class MetadataRecord:

    id: Optional[int] = None

    audit_id: int = 0

    meta_key: str = ""

    meta_value: str = ""