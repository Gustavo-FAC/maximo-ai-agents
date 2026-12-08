"""Conexão com o Postgres: toda transação da aplicação carrega o cliente da sessão.

``Database.tenant(tenant_id)`` abre a transação com ``app.tenant_id`` (``SET LOCAL``,
some no fim da transação, seguro com pool). As políticas de RLS usam esse valor; sem
ele a aplicação não enxerga linha nenhuma.

Driver síncrono (psycopg 3 + pool): o assíncrono não roda no loop padrão do Windows.
Código assíncrono chama via ``asyncio.to_thread``.
"""

import re
from collections.abc import Iterator
from contextlib import contextmanager

import psycopg
from psycopg_pool import ConnectionPool
from pydantic import SecretStr

TENANT_ID_PATTERN = re.compile(r"^[a-z][a-z0-9_]{1,39}$")


class DatabaseError(RuntimeError):
    """Falha de configuração ou acesso ao banco (mensagem sem senha)."""


def check_tenant_id(tenant_id: str) -> str:
    if not isinstance(tenant_id, str) or not TENANT_ID_PATTERN.match(tenant_id):
        raise DatabaseError(f"Invalid tenant id: {tenant_id!r}.")
    return tenant_id


def _conninfo(url: SecretStr, name: str) -> str:
    value = url.get_secret_value()
    if not value:
        raise DatabaseError(f"Set {name} in .env.")
    return value


class Database:
    """Pool de conexões do papel da aplicação (sujeito à RLS)."""

    def __init__(self, url: SecretStr, *, min_size: int = 1, max_size: int = 5) -> None:
        self._pool = ConnectionPool(
            _conninfo(url, "DATABASE_URL"),
            min_size=min_size,
            max_size=max_size,
            open=False,
            kwargs={"autocommit": False},
        )

    def open(self) -> "Database":
        try:
            self._pool.open(wait=True, timeout=10)
        except Exception as e:  # sem a string de conexão (tem senha) na mensagem
            raise DatabaseError(
                f"Could not connect to the database ({type(e).__name__})."
            ) from None
        return self

    def close(self) -> None:
        self._pool.close()

    def __enter__(self) -> "Database":
        return self.open()

    def __exit__(self, *exc) -> None:
        self.close()

    @contextmanager
    def tenant(self, tenant_id: str) -> Iterator[psycopg.Connection]:
        """Transação com a RLS presa ao cliente; commit no fim, rollback em erro."""
        check_tenant_id(tenant_id)
        with self._pool.connection() as conn, conn.transaction():
            conn.execute("SELECT set_config('app.tenant_id', %s, true)", (tenant_id,))
            yield conn


@contextmanager
def admin_connection(url: SecretStr) -> Iterator[psycopg.Connection]:
    """Conexão do dono das tabelas (migração e CLI de admin; não passa pela RLS).

    Autocommit: cada comando vale na hora; ``conn.transaction()`` agrupa quando preciso.
    """
    try:
        conn = psycopg.connect(
            _conninfo(url, "DATABASE_ADMIN_URL"), connect_timeout=10, autocommit=True
        )
    except psycopg.OperationalError:
        raise DatabaseError("Could not connect to the database as admin.") from None
    with conn:
        yield conn
