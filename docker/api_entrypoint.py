"""Container entrypoint: apply Alembic migrations, seed empty DB once, then start uvicorn."""

import os
import subprocess
import sys
from pathlib import Path

from sqlalchemy import create_engine, text

SEED_SQL = Path("/app/db/seed.sql")


def run_migrations() -> None:
    subprocess.run(["alembic", "upgrade", "head"], check=True)


def seed_if_empty() -> None:
    db_url = os.environ["BOOKNEST_DATABASE_URL"]
    engine = create_engine(db_url)
    try:
        with engine.connect() as conn:
            authors_count = conn.scalar(text("SELECT COUNT(*) FROM authors")) or 0
            if authors_count == 0 and SEED_SQL.exists():
                raw_conn = conn.connection
                with raw_conn.cursor() as cur:
                    cur.execute(SEED_SQL.read_text(encoding="utf-8"))
                raw_conn.commit()
                print("[entrypoint] Database was empty -> applied db/seed.sql", flush=True)
            else:
                print(
                    f"[entrypoint] Existing data detected ({authors_count} authors) "
                    "-> skipping seed",
                    flush=True,
                )
    finally:
        engine.dispose()


def main() -> None:
    run_migrations()
    seed_if_empty()
    os.execvp(
        "uvicorn",
        ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"],
    )


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"[entrypoint] Startup failed: {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
