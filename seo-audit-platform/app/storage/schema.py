"""
Module: schema.py

Purpose:
Creates all database tables required by the SEO AI Agent.
"""

from loguru import logger

from app.storage.database import Database


class DatabaseSchema:

    def __init__(self, database: Database):

        self.database = database

    # =====================================================

    def create_tables(self):

        connection = self.database.connect()

        cursor = connection.cursor()

        logger.info("Creating database tables...")

        # -------------------------------------------------
        # BATCHES
        # -------------------------------------------------
        # A batch groups together a set of audits that were run as one
        # unit -- e.g. "our site + 3 competitors" submitted together.
        # Single ad-hoc audits (the original /audit endpoint) simply
        # have no batch_id and are unaffected.

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS batches (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            label TEXT,

            created_at DATETIME DEFAULT CURRENT_TIMESTAMP

        );
        """)

        # -------------------------------------------------
        # AUDITS
        # -------------------------------------------------

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS audits (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            url TEXT NOT NULL,

            title TEXT,

            timestamp TEXT NOT NULL,

            overall_score REAL,

            overall_grade TEXT,

            health TEXT,

            html_path TEXT,

            pdf_path TEXT,

            batch_id INTEGER,

            role TEXT,

            label TEXT,

            created_at DATETIME DEFAULT CURRENT_TIMESTAMP,

            FOREIGN KEY(batch_id)

                REFERENCES batches(id)

                ON DELETE SET NULL

        );
        """)

        # -------------------------------------------------
        # Backfill columns for databases created before batch
        # support existed. CREATE TABLE IF NOT EXISTS above does
        # not alter a pre-existing "audits" table, so these ALTERs
        # bring older databases up to date. Each is wrapped since
        # SQLite raises if the column is already present.
        # -------------------------------------------------

        for column_def in (
            "ALTER TABLE audits ADD COLUMN batch_id INTEGER",
            "ALTER TABLE audits ADD COLUMN role TEXT",
            "ALTER TABLE audits ADD COLUMN label TEXT",
        ):

            try:
                cursor.execute(column_def)
            except Exception:
                pass  # column already exists

        # -------------------------------------------------
        # ANALYZER RESULTS
        # -------------------------------------------------

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS analyzer_results (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            audit_id INTEGER NOT NULL,

            analyzer TEXT NOT NULL,

            score REAL,

            status TEXT,

            issues TEXT,

            recommendations TEXT,

            FOREIGN KEY(audit_id)

                REFERENCES audits(id)

                ON DELETE CASCADE

        );
        """)

        # -------------------------------------------------
        # METADATA
        # -------------------------------------------------

        cursor.execute("""
        CREATE TABLE IF NOT EXISTS metadata (

            id INTEGER PRIMARY KEY AUTOINCREMENT,

            audit_id INTEGER NOT NULL,

            meta_key TEXT,

            meta_value TEXT,

            FOREIGN KEY(audit_id)

                REFERENCES audits(id)

                ON DELETE CASCADE

        );
        """)

        # -------------------------------------------------
        # INDEXES
        # -------------------------------------------------

        cursor.execute("""

        CREATE INDEX IF NOT EXISTS idx_url

        ON audits(url);

        """)

        cursor.execute("""

        CREATE INDEX IF NOT EXISTS idx_timestamp

        ON audits(timestamp);

        """)

        cursor.execute("""

        CREATE INDEX IF NOT EXISTS idx_analyzer

        ON analyzer_results(analyzer);

        """)

        cursor.execute("""

        CREATE INDEX IF NOT EXISTS idx_batch_id

        ON audits(batch_id);

        """)

        self.database.commit()

        logger.success("Database schema initialized.")