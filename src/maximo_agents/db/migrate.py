"""Migrações em SQL puro (db/migrations/NNNN_nome.sql), aplicadas em ordem, uma vez.

Roda com a conexão do dono (DATABASE_ADMIN_URL). Cada arquivo numa transação; a
versão aplicada fica em ``schema_migrations``.
"""

import re
from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).parent / "migrations"
_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


def migration_files(directory: Path = MIGRATIONS_DIR) -> list[Path]:
    files = sorted(p for p in directory.iterdir() if p.suffix == ".sql")
    bad = [p.name for p in files if not _NAME.match(p.name)]
    if bad:
        raise ValueError(f"Bad migration file names: {bad}.")
    return files


def migrate(conn: psycopg.Connection, directory: Path = MIGRATIONS_DIR) -> list[str]:
    """Aplica as migrações pendentes; devolve os nomes aplicadas agora."""
    with conn.transaction():
        conn.execute(
            "CREATE TABLE IF NOT EXISTS schema_migrations ("
            " version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())"
        )
        conn.execute("REVOKE ALL ON schema_migrations FROM PUBLIC")
    done = {row[0] for row in conn.execute("SELECT version FROM schema_migrations")}
    applied = []
    for path in migration_files(directory):
        if path.stem in done:
            continue
        with conn.transaction():
            # Sem parâmetros: o psycopg aceita vários comandos num execute.
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (version) VALUES (%s)", (path.stem,))
        applied.append(path.stem)
    return applied
