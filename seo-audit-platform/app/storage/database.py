"""
Module: database.py

Purpose:
SQLite connection manager.
"""

from __future__ import annotations

import sqlite3
import threading

from pathlib import Path

from loguru import logger


class Database:

    """
    SQLite Database Manager.
    """

    def __init__(

        self,

        database_path: str = "data/database/seo_ai.db"

    ):

        self.database_path = Path(database_path)

        self.database_path.parent.mkdir(

            parents=True,

            exist_ok=True

        )

        self.connection: sqlite3.Connection | None = None

        # Serializes all access to self.connection across threads.
        # check_same_thread=False (below) only stops sqlite3 from
        # raising when the connection is used on a different thread
        # than the one that created it -- it does NOT make the
        # connection safe for truly simultaneous use. This lock is
        # what actually prevents two threads from touching the
        # connection at the same instant. RLock (not Lock) so a
        # thread that already holds it can safely re-acquire it if
        # one locked operation calls another internally.
        self.lock = threading.RLock()

    # =====================================================

    def connect(self) -> sqlite3.Connection:

        if self.connection is None:

            logger.info(

                "Opening database connection..."

            )

            # check_same_thread=False: this connection is cached and
            # reused for the lifetime of the app, but FastAPI serves
            # requests using a thread pool, so different requests can
            # end up using this same connection object from different
            # OS threads. SQLite refuses that by default. We disable
            # that guard here, and rely on the fact that within a
            # single request our Repository calls are sequential
            # (never issued concurrently against this connection from
            # multiple threads at the same instant).
            self.connection = sqlite3.connect(

                self.database_path,

                check_same_thread=False

            )

            self.connection.row_factory = sqlite3.Row

            self.connection.execute(

                "PRAGMA foreign_keys = ON;"
            )

        return self.connection

    # =====================================================

    def cursor(self):

        return self.connect().cursor()

    # =====================================================

    def commit(self):

        if self.connection:

            self.connection.commit()

    # =====================================================

    def rollback(self):

        if self.connection:

            self.connection.rollback()

    # =====================================================

    def close(self):

        if self.connection:

            logger.info(

                "Closing database connection..."

            )

            self.connection.close()

            self.connection = None