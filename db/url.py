from os import getenv
from urllib.parse import quote


def get_db_url() -> str:
    user = getenv("DB_USER", "ai")
    password = quote(getenv("DB_PASS", "ai"), safe="")
    host = getenv("DB_HOST", "localhost")
    port = getenv("DB_PORT", "5432")
    database = getenv("DB_DATABASE", "ai")
    return f"postgresql+psycopg://{user}:{password}@{host}:{port}/{database}"


db_url = get_db_url()
