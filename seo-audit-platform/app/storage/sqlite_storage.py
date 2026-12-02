"""
Module: sqlite_storage.py

Purpose:
SQLite implementation of the storage layer.
"""

from __future__ import annotations

import json

from typing import List
from typing import Optional

from loguru import logger

from app.reports.audit_report import SEOAuditReport

from app.storage.base_storage import BaseStorage
from app.storage.database import Database
from app.storage.repository import Repository
from app.storage.schema import DatabaseSchema


class SQLiteStorage(BaseStorage):

    """
    SQLite implementation of BaseStorage.
    """

    # =====================================================
    # Initialization
    # =====================================================

    def __init__(

        self,

        database_path: str = "data/database/seo_ai.db"

    ):

        logger.info(
            "Initializing SQLite Storage..."
        )

        self.database = Database(database_path)

        self.schema = DatabaseSchema(
            self.database
        )

    # =====================================================
    # Connection
    # =====================================================

    def connect(self) -> None:

        self.database.connect()

    def close(self) -> None:

        self.database.close()

    # =====================================================
    # Schema
    # =====================================================

    def initialize(self) -> None:

        self.schema.create_tables()

    # =====================================================
    # Serialization Helpers
    # =====================================================

    @staticmethod
    def _serialize(value):

        try:

            return json.dumps(value)

        except Exception:

            return json.dumps(str(value))

    @staticmethod
    def _deserialize(value):

        if value is None:

            return None

        try:

            return json.loads(value)

        except Exception:

            return value

    # =====================================================
    # Repository
    # =====================================================

    @property
    def repository(self) -> Repository:

        return Repository(

            self.database.connect()

        )

    # =====================================================
    # CRUD
    # =====================================================

    def save_audit(

        self,

        report: SEOAuditReport,

        batch_id: Optional[int] = None,

        role: Optional[str] = None,

        label: Optional[str] = None

    ) -> int:

        with self.database.lock:

            logger.info(

                "SQLiteStorage: Saving report..."

            )

            audit_id = self.repository.save_report(

                report,

                batch_id=batch_id,

                role=role,

                label=label

            )

            logger.success(

                f"SQLiteStorage: Report saved ({audit_id})"

            )

            return audit_id

    # =====================================================
    # Batches
    # =====================================================

    def create_batch(

        self,

        label: Optional[str] = None

    ) -> int:

        with self.database.lock:

            return self.repository.insert_batch(label)

    def get_batch(

        self,

        batch_id: int

    ):

        with self.database.lock:

            return self.repository.get_batch(batch_id)

    def list_batches(self) -> List:

        with self.database.lock:

            return self.repository.list_batches()

    def list_batch_audits(

        self,

        batch_id: int

    ) -> List:

        with self.database.lock:

            return self.repository.list_audits_by_batch(batch_id)

    # =====================================================
    # Read Model (summary, no full ParsedPage reconstruction)
    # =====================================================

    def get_audit_detail(

        self,

        audit_id: int

    ) -> Optional[dict]:
        """
        Returns a JSON-friendly summary of one audit: the audits row
        plus its per-analyzer results and stored metadata. This is
        intentionally lighter than load_audit() -- it does not
        reconstruct a full SEOAuditReport/ParsedPage, which the
        current schema does not retain enough data to rebuild
        exactly. Use this for read-only API/report browsing.
        """

        with self.database.lock:

            row = self.repository.get_report(audit_id)

            if row is None:
                return None

            return {
                "id": row["id"],
                "url": row["url"],
                "title": row["title"],
                "timestamp": row["timestamp"],
                "overall_score": row["overall_score"],
                "overall_grade": row["overall_grade"],
                "health": row["health"],
                "html_path": row["html_path"],
                "pdf_path": row["pdf_path"],
                "batch_id": row["batch_id"] if "batch_id" in row.keys() else None,
                "role": row["role"] if "role" in row.keys() else None,
                "label": row["label"] if "label" in row.keys() else None,
                "created_at": row["created_at"],
                "analyzer_results": self.repository.get_analyzer_results(audit_id),
                "metadata": self.repository.get_metadata(audit_id),
            }

    # =====================================================
    # Load Audit
    # =====================================================

    def load_audit(

        self,

        audit_id: int

    ) -> Optional[SEOAuditReport]:
        """
        NOTE: The current schema stores analyzer scores/issues and
        raw metadata, but not the full ParsedPage, so a byte-for-byte
        SEOAuditReport cannot be reconstructed from the database alone.
        Use get_audit_detail() for a JSON-friendly summary instead.
        This method is kept for BaseStorage compatibility and safely
        returns None rather than raising if full reconstruction isn't
        possible.
        """

        with self.database.lock:

            logger.info(

                f"Loading audit {audit_id}..."

            )

            if not self.repository.exists(audit_id):

                logger.warning(

                    f"Audit {audit_id} not found."

                )

                return None

            logger.warning(

                "load_audit() cannot fully reconstruct a SEOAuditReport "

                "from the current schema; use get_audit_detail() instead."

            )

            return None

    # =====================================================
    # Update Audit
    # =====================================================

    def update_audit(

        self,

        report: SEOAuditReport

    ) -> None:
        """
        NOTE: not yet implemented -- Repository has no update_report()
        counterpart. No current code path calls this. Kept for
        BaseStorage compatibility; raises clearly instead of silently
        no-op-ing or crashing with an AttributeError deep in Repository.
        """

        raise NotImplementedError(
            "update_audit() is not implemented yet. "
            "Delete and re-save the audit instead."
        )

    # =====================================================
    # Delete Audit
    # =====================================================

    def delete_audit(

        self,

        audit_id: int

    ) -> bool:

        with self.database.lock:

            logger.info(

                f"Deleting audit {audit_id}..."

            )

            deleted = self.repository.delete_report(

                audit_id

            )

            if deleted:

                logger.success(

                    "Audit deleted."

                )

            else:

                logger.warning(

                    "Audit not found."

                )

            return deleted

    # =====================================================
    # Exists
    # =====================================================

    def exists(

        self,

        audit_id: int

    ) -> bool:

        with self.database.lock:

            return self.repository.exists(

                audit_id

            )

    # =====================================================
    # List Audits
    # =====================================================

    def list_audits(

        self

    ) -> List:

        with self.database.lock:

            return self.repository.list_reports()

    # =====================================================
    # Search
    # =====================================================

    def search(

        self,

        keyword: str

    ) -> List:

        with self.database.lock:

            return self.repository.search_reports(

                keyword

            )

    # =====================================================
    # Statistics
    # =====================================================

    def total_reports(

        self

    ) -> int:

        return len(

            self.list_audits()

        )

    def latest_report(

        self

    ):

        reports = self.list_audits()

        if not reports:

            return None

        return reports[0]