"""
Module: base_storage.py

Purpose:
Defines the abstract storage interface for the SEO AI Agent.

Every storage backend (SQLite, PostgreSQL, MySQL, etc.)
must implement this interface.
"""

from __future__ import annotations

from abc import ABC
from abc import abstractmethod

from typing import List
from typing import Optional

from app.reports.audit_report import SEOAuditReport


class BaseStorage(ABC):
    """
    Abstract storage interface.
    """

    # =====================================================
    # Connection
    # =====================================================

    @abstractmethod
    def connect(self) -> None:
        """
        Open database connection.
        """
        pass

    @abstractmethod
    def close(self) -> None:
        """
        Close database connection.
        """
        pass

    # =====================================================
    # Schema
    # =====================================================

    @abstractmethod
    def initialize(self) -> None:
        """
        Create required tables.
        """
        pass

    # =====================================================
    # CRUD
    # =====================================================

    @abstractmethod
    def save_audit(
        self,
        report: SEOAuditReport
    ) -> int:
        """
        Save an audit report.

        Returns:
            Audit ID
        """
        pass

    @abstractmethod
    def load_audit(
        self,
        audit_id: int
    ) -> Optional[SEOAuditReport]:
        """
        Load audit by ID.
        """
        pass

    @abstractmethod
    def update_audit(
        self,
        report: SEOAuditReport
    ) -> None:
        """
        Update an existing audit.
        """
        pass

    @abstractmethod
    def delete_audit(
        self,
        audit_id: int
    ) -> bool:
        """
        Delete audit.

        Returns:
            True if deleted.
        """
        pass

    # =====================================================
    # Queries
    # =====================================================

    @abstractmethod
    def list_audits(self) -> List:
        """
        Return all audits.
        """
        pass

    @abstractmethod
    def search(
        self,
        keyword: str
    ) -> List:
        """
        Search audits.
        """
        pass

    @abstractmethod
    def exists(
        self,
        audit_id: int
    ) -> bool:
        """
        Check audit existence.
        """
        pass