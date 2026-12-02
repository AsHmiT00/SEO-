"""
Module: repository.py

Purpose:
Repository layer for SQLite.
Contains all SQL queries.
"""

from __future__ import annotations

import json
import sqlite3

from typing import List
from typing import Optional

from loguru import logger

from app.reports.audit_report import SEOAuditReport


class Repository:

    def __init__(
        self,
        connection: sqlite3.Connection
    ):

        self.connection = connection

        self.cursor = connection.cursor()

    # =====================================================
    # Helpers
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
    # Transactions
    # =====================================================

    def commit(self):

        self.connection.commit()

    def rollback(self):

        self.connection.rollback()

    # =====================================================
    # Audit Inserts
    # =====================================================

    def insert_audit(

        self,

        url,

        title,

        timestamp,

        overall_score,

        overall_grade,

        health,

        html_path,

        pdf_path,

        batch_id=None,

        role=None,

        label=None

    ) -> int:

        self.cursor.execute(

            """
            INSERT INTO audits(

                url,

                title,

                timestamp,

                overall_score,

                overall_grade,

                health,

                html_path,

                pdf_path,

                batch_id,

                role,

                label

            )

            VALUES(?,?,?,?,?,?,?,?,?,?,?)
            """,

            (

                url,

                title,

                timestamp,

                overall_score,

                overall_grade,

                health,

                html_path,

                pdf_path,

                batch_id,

                role,

                label

            )

        )

        return self.cursor.lastrowid

    # =====================================================

    def insert_analyzer(

        self,

        audit_id,

        analyzer,

        score,

        status,

        issues,

        recommendations

    ):

        self.cursor.execute(

            """
            INSERT INTO analyzer_results(

                audit_id,

                analyzer,

                score,

                status,

                issues,

                recommendations

            )

            VALUES(?,?,?,?,?,?)

            """,

            (

                audit_id,

                analyzer,

                score,

                status,

                self._serialize(issues),

                self._serialize(recommendations)

            )

        )

    # =====================================================

    def insert_metadata(

        self,

        audit_id,

        key,

        value

    ):

        self.cursor.execute(

            """
            INSERT INTO metadata(

                audit_id,

                meta_key,

                meta_value

            )

            VALUES(?,?,?)

            """,

            (

                audit_id,

                key,

                self._serialize(value)

            )

        )

    # =====================================================
    # Save Report
    # =====================================================

    def save_report(

        self,

        report: SEOAuditReport,

        batch_id: int = None,

        role: str = None,

        label: str = None

    ) -> int:

        logger.info(
            "Repository: Saving complete report..."
        )

        audit_id = self.insert_audit(

            url=report.url,

            title=report.page.title,

            timestamp=report.timestamp,

            overall_score=report.overall_score,

            overall_grade=report.overall_grade,

            health=report.metadata.get(
                "health",
                ""
            ),

            html_path=report.metadata.get(
                "html_path",
                ""
            ),

            pdf_path=report.metadata.get(
                "pdf_path",
                ""
            ),

            batch_id=batch_id,

            role=role,

            label=label

        )

        # --------------------------------------------------
        # Analyzer Results
        # --------------------------------------------------

        for analyzer_name, result in report.analyzer_results.items():

            self.insert_analyzer(

                audit_id=audit_id,

                analyzer=analyzer_name,

                score=result.score,

                status=result.status,

                issues=result.issues,

                recommendations=result.recommendations

            )

        # --------------------------------------------------
        # Metadata
        # --------------------------------------------------

        for key, value in report.metadata.items():

            self.insert_metadata(

                audit_id=audit_id,

                key=key,

                value=value

            )

        self.commit()

        logger.success(

            f"Repository: Report saved ({audit_id})"

        )

        return audit_id

    # =====================================================
    # Exists
    # =====================================================

    def exists(

        self,

        audit_id: int

    ) -> bool:

        self.cursor.execute(

            """

            SELECT COUNT(*)

            FROM audits

            WHERE id = ?

            """,

            (audit_id,)

        )

        count = self.cursor.fetchone()[0]

        return count > 0

    # =====================================================
    # List Reports
    # =====================================================

    def list_reports(

        self

    ) -> List[sqlite3.Row]:

        self.cursor.execute(

            """

            SELECT *

            FROM audits

            ORDER BY created_at DESC

            """

        )

        return self.cursor.fetchall()

        # =====================================================
    # Get Report
    # =====================================================

    def get_report(

        self,

        audit_id: int

    ) -> Optional[sqlite3.Row]:

        self.cursor.execute(

            """

            SELECT *

            FROM audits

            WHERE id = ?

            LIMIT 1

            """,

            (audit_id,)

        )

        return self.cursor.fetchone()

        # =====================================================
    # Delete Report
    # =====================================================

    def delete_report(

        self,

        audit_id: int

    ) -> bool:

        self.cursor.execute(

            """

            DELETE

            FROM audits

            WHERE id = ?

            """,

            (audit_id,)

        )

        self.commit()

        return self.cursor.rowcount > 0

        # =====================================================
    # Search Reports
    # =====================================================

    def search_reports(

        self,

        keyword: str

    ) -> List[sqlite3.Row]:

        like = f"%{keyword}%"

        self.cursor.execute(

            """

            SELECT *

            FROM audits

            WHERE

                url LIKE ?

                OR title LIKE ?

                OR overall_grade LIKE ?

            ORDER BY created_at DESC

            """,

            (

                like,

                like,

                like

            )

        )

        return self.cursor.fetchall()
    # =====================================================
    # Batches
    # =====================================================
    # A batch groups several audits (e.g. "our site" + N
    # competitors) that were submitted together, so they can be
    # retrieved and compared as one unit.

    def insert_batch(

        self,

        label: Optional[str] = None

    ) -> int:

        self.cursor.execute(

            """
            INSERT INTO batches(label)
            VALUES(?)
            """,

            (label,)

        )

        self.commit()

        return self.cursor.lastrowid

    # =====================================================

    def get_batch(

        self,

        batch_id: int

    ) -> Optional[sqlite3.Row]:

        self.cursor.execute(

            """
            SELECT * FROM batches WHERE id = ? LIMIT 1
            """,

            (batch_id,)

        )

        return self.cursor.fetchone()

    # =====================================================

    def list_batches(

        self

    ) -> List[sqlite3.Row]:

        self.cursor.execute(

            """
            SELECT * FROM batches ORDER BY created_at DESC
            """

        )

        return self.cursor.fetchall()

    # =====================================================

    def list_audits_by_batch(

        self,

        batch_id: int

    ) -> List[sqlite3.Row]:

        self.cursor.execute(

            """
            SELECT * FROM audits
            WHERE batch_id = ?
            ORDER BY
                CASE role WHEN 'primary' THEN 0 ELSE 1 END,
                created_at ASC
            """,

            (batch_id,)

        )

        return self.cursor.fetchall()

    # =====================================================
    # Analyzer Results / Metadata Lookup
    # =====================================================
    # Used to assemble a full JSON-friendly view of a single audit
    # (analyzer scores + issues) for the read API, without needing
    # to reconstruct a full SEOAuditReport/ParsedPage object.

    def get_analyzer_results(

        self,

        audit_id: int

    ) -> List[dict]:

        self.cursor.execute(

            """
            SELECT analyzer, score, status, issues, recommendations
            FROM analyzer_results
            WHERE audit_id = ?
            """,

            (audit_id,)

        )

        rows = self.cursor.fetchall()

        return [

            {
                "analyzer": row["analyzer"],
                "score": row["score"],
                "status": row["status"],
                "issues": self._deserialize(row["issues"]) or [],
                "recommendations": self._deserialize(row["recommendations"]) or [],
            }

            for row in rows

        ]

    # =====================================================

    def get_metadata(

        self,

        audit_id: int

    ) -> dict:

        self.cursor.execute(

            """
            SELECT meta_key, meta_value
            FROM metadata
            WHERE audit_id = ?
            """,

            (audit_id,)

        )

        rows = self.cursor.fetchall()

        return {
            row["meta_key"]: self._deserialize(row["meta_value"])
            for row in rows
        }
