
"""Gestion des connexions aux bases de données."""

import os
from contextlib import contextmanager

from cassandra import ConsistencyLevel
from psycopg.rows import dict_row

from data_pipeline.load_postgres import get_connection
from data_pipeline.load_cassandra import get_cluster


@contextmanager
def postgres_cursor():
    """Ouvre un curseur PostgreSQL retournant des dictionnaires."""

    with get_connection() as conn:
        with conn.cursor(row_factory=dict_row) as cursor:
            yield cursor


@contextmanager
def cassandra_session():
    """Ouvre et ferme proprement une session Cassandra."""

    cluster = get_cluster()

    try:
        session = cluster.connect(
            os.getenv("CASSANDRA_KEYSPACE", "mobility")
        )

        session.default_timeout = 15
        session.default_consistency_level = (
            ConsistencyLevel.QUORUM
        )

        yield session

    finally:
        cluster.shutdown()
