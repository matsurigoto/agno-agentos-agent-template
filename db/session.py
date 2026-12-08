from functools import lru_cache

from agno.db.postgres import PostgresDb

from db.url import db_url


@lru_cache(maxsize=1)
def get_postgres_db() -> PostgresDb:
    """Shared AgentOS database for sessions, memories, knowledge contents and metrics."""
    return PostgresDb(id="agentos-db", db_url=db_url)
