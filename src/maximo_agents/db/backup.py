"""Backup do banco multi-cliente para o OCI Object Storage.

    uv run python -m maximo_agents.db.backup              # dump e envio ao bucket
    uv run python -m maximo_agents.db.backup --local DIR  # só o dump, em DIR (teste)

- ``pg_dump --format=custom`` com o papel dono (DATABASE_ADMIN_URL). O dono não passa
  pela RLS: o arquivo tem todos os clientes. A senha vai por ``PGPASSWORD``, nunca na
  linha de comando (que aparece no ``ps``).
- Envio ao bucket OCI_BACKUP_BUCKET com a mesma autenticação do Vault (OCI_AUTH). Nome
  com data e hora UTC, nunca repetido: a VM só precisa de OBJECT_CREATE (sem apagar nem
  sobrescrever). A retenção é regra de ciclo de vida do bucket.
- O arquivo tem cadastro (e-mails) e auditoria, sem segredos: o banco guarda só OCIDs.

Restaurar (superusuário, num banco novo; os papéis vêm do ``bootstrap.sql``):
    sudo -u postgres createdb -O maximo_agents_owner maximo_agents_restore
    sudo -u postgres pg_restore --exit-on-error -d maximo_agents_restore ARQUIVO.dump
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from psycopg.conninfo import conninfo_to_dict, make_conninfo
from pydantic import SecretStr

from maximo_agents.config.oci import OciConfigError, oci_client_kwargs
from maximo_agents.config.settings import Settings, get_settings

OBJECT_PREFIX = "postgres/"
DUMP_TIMEOUT_SECONDS = 600


class BackupError(RuntimeError):
    """Falha no dump ou no envio. A mensagem nunca contém senha."""


def dump_command(url: SecretStr, out: Path) -> tuple[list[str], dict[str, str]]:
    """Comando do pg_dump e ambiente, com a senha só no ambiente."""
    if not url.get_secret_value():
        raise BackupError("Set DATABASE_ADMIN_URL in .env.")
    try:
        params = conninfo_to_dict(url.get_secret_value())
    except Exception:  # a mensagem do psycopg pode repetir a URL
        raise BackupError("DATABASE_ADMIN_URL is not a valid connection URL.") from None
    password = params.pop("password", None)
    pg_dump = shutil.which("pg_dump")
    if pg_dump is None:
        raise BackupError("pg_dump not found (install postgresql-client).")
    cmd = [
        pg_dump,
        "--format=custom",
        "--no-password",
        f"--file={out}",
        f"--dbname={make_conninfo(**params)}",
    ]
    env = dict(os.environ)
    if password:
        env["PGPASSWORD"] = str(password)
    return cmd, env


def run_dump(settings: Settings, out: Path) -> int:
    """Gera o dump em ``out`` e devolve o tamanho em bytes."""
    cmd, env = dump_command(settings.database_admin_url, out)
    try:
        result = subprocess.run(  # noqa: S603 (comando montado aqui, sem shell)
            cmd, env=env, capture_output=True, text=True, timeout=DUMP_TIMEOUT_SECONDS
        )
    except subprocess.TimeoutExpired:
        raise BackupError(f"pg_dump took more than {DUMP_TIMEOUT_SECONDS} s.") from None
    if result.returncode != 0:
        lines = result.stderr.strip().splitlines()
        detail = f": {lines[-1]}" if lines else ""
        raise BackupError(f"pg_dump failed (exit {result.returncode}){detail}")
    return out.stat().st_size


def object_name(now: datetime) -> str:
    return f"{OBJECT_PREFIX}maximo_agents-{now.astimezone(UTC):%Y%m%dT%H%M%SZ}.dump"


def upload(settings: Settings, path: Path, name: str, client=None) -> None:
    """Envia o arquivo ao bucket (cria objeto novo; nunca sobrescreve)."""
    import oci

    if not settings.oci_backup_bucket:
        raise BackupError("Set OCI_BACKUP_BUCKET in .env.")
    try:
        if client is None:
            client = oci.object_storage.ObjectStorageClient(**oci_client_kwargs(settings))
        namespace = client.get_namespace().data
        with path.open("rb") as body:
            # if_none_match="*": falha se o nome já existir, em vez de sobrescrever.
            client.put_object(namespace, settings.oci_backup_bucket, name, body, if_none_match="*")
    except OciConfigError as e:
        raise BackupError(str(e)) from e
    except oci.exceptions.ServiceError as e:
        raise BackupError(f"Upload failed (HTTP {e.status}, {e.code}).") from None


def backup(settings: Settings, local_dir: Path | None = None, now: datetime | None = None) -> str:
    """Faz o backup e devolve a descrição do resultado."""
    name = object_name(now or datetime.now(UTC))
    if local_dir is not None:
        out = local_dir / Path(name).name
        size = run_dump(settings, out)
        return f"Dump local: {out} ({size} bytes)."
    if not settings.oci_backup_bucket:
        raise BackupError("Set OCI_BACKUP_BUCKET in .env.")
    with tempfile.TemporaryDirectory(prefix="maximo-agents-backup-") as tmp:
        out = Path(tmp) / Path(name).name
        size = run_dump(settings, out)
        upload(settings, out, name)
    return f"Backup enviado: {settings.oci_backup_bucket}/{name} ({size} bytes)."


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="python -m maximo_agents.db.backup")
    parser.add_argument("--local", type=Path, help="Só gera o dump nesta pasta (sem envio)")
    args = parser.parse_args(argv)
    try:
        print(backup(get_settings(), args.local))
    except BackupError as e:
        print(f"Erro: {e}", file=sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
