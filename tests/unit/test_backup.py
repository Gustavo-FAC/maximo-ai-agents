"""Backup do banco: comando do pg_dump sem senha à vista, nome do objeto e envio."""

import subprocess
from datetime import UTC, datetime, timedelta, timezone
from pathlib import Path

import oci
import pytest
from pydantic import SecretStr

from maximo_agents.config.settings import Settings
from maximo_agents.db import backup as bk

# Senha falsa, só para conferir que não vaza para a linha de comando.
URL = "postgresql://maximo_agents_owner:s3nh4-forte@localhost:5432/maximo_agents"  # gitleaks:allow
NOW = datetime(2026, 12, 8, 3, 15, 7, tzinfo=UTC)


def settings(**kw) -> Settings:
    base = {"database_admin_url": SecretStr(URL), "oci_backup_bucket": "maximo-agents-backup"}
    return Settings(_env_file=None, **(base | kw))


@pytest.fixture(autouse=True)
def fake_pg_dump(monkeypatch):
    monkeypatch.setattr(bk.shutil, "which", lambda name: f"/usr/bin/{name}")


def test_password_only_in_environment(tmp_path):
    cmd, env = bk.dump_command(SecretStr(URL), tmp_path / "x.dump")
    assert all("s3nh4-forte" not in part for part in cmd)
    assert env["PGPASSWORD"] == "s3nh4-forte"
    assert "--format=custom" in cmd and "--no-password" in cmd
    dbname = next(p for p in cmd if p.startswith("--dbname="))
    assert "user=maximo_agents_owner" in dbname and "dbname=maximo_agents" in dbname


def test_url_without_password_sets_no_pgpassword(tmp_path, monkeypatch):
    monkeypatch.delenv("PGPASSWORD", raising=False)
    _, env = bk.dump_command(SecretStr("postgresql://u@localhost/db"), tmp_path / "x.dump")
    assert "PGPASSWORD" not in env


def test_missing_or_invalid_url(tmp_path):
    with pytest.raises(bk.BackupError, match="DATABASE_ADMIN_URL"):
        bk.dump_command(SecretStr(""), tmp_path / "x.dump")
    bad = "postgresql://u:s3nh4@localhost/db?parametro_inexistente=1"
    with pytest.raises(bk.BackupError, match="not a valid") as e:
        bk.dump_command(SecretStr(bad), tmp_path / "x.dump")
    assert "s3nh4" not in str(e.value)


def test_pg_dump_missing(tmp_path, monkeypatch):
    monkeypatch.setattr(bk.shutil, "which", lambda name: None)
    with pytest.raises(bk.BackupError, match="pg_dump not found"):
        bk.dump_command(SecretStr(URL), tmp_path / "x.dump")


def test_dump_failure_reports_last_stderr_line(tmp_path, monkeypatch):
    def fail(cmd, **kw):
        return subprocess.CompletedProcess(cmd, 1, "", "pg_dump: error: one\nFATAL: no access\n")

    monkeypatch.setattr(bk.subprocess, "run", fail)
    with pytest.raises(bk.BackupError, match=r"exit 1\): FATAL: no access"):
        bk.run_dump(settings(), tmp_path / "x.dump")


def test_object_name_is_utc():
    local = NOW.astimezone(timezone(timedelta(hours=-3)))
    assert bk.object_name(local) == "postgres/maximo_agents-20261208T031507Z.dump"


class FakeObjectStorage:
    def __init__(self, error: Exception | None = None):
        self.error = error
        self.calls = []

    def get_namespace(self):
        return type("R", (), {"data": "ns1"})()

    def put_object(self, namespace, bucket, name, body, **kw):
        if self.error:
            raise self.error
        self.calls.append((namespace, bucket, name, body.read(), kw))


def test_upload_creates_new_object_only(tmp_path):
    f = tmp_path / "x.dump"
    f.write_bytes(b"PGDMP-data")
    client = FakeObjectStorage()
    bk.upload(settings(), f, "postgres/a.dump", client)
    assert client.calls == [
        ("ns1", "maximo-agents-backup", "postgres/a.dump", b"PGDMP-data", {"if_none_match": "*"})
    ]


def test_upload_error_has_status_only(tmp_path):
    f = tmp_path / "x.dump"
    f.write_bytes(b"x")
    err = oci.exceptions.ServiceError(404, "BucketNotFound", {}, "detalhe do servidor")
    with pytest.raises(bk.BackupError, match=r"HTTP 404, BucketNotFound\)\.$"):
        bk.upload(settings(), f, "postgres/a.dump", FakeObjectStorage(err))


def test_backup_requires_bucket():
    with pytest.raises(bk.BackupError, match="OCI_BACKUP_BUCKET"):
        bk.backup(settings(oci_backup_bucket=""))


def test_backup_dumps_and_uploads_then_removes_temp(monkeypatch):
    seen = {}

    def fake_dump(s, out: Path) -> int:
        out.write_bytes(b"PGDMP")
        seen["out"] = out
        return 5

    def fake_upload(s, path, name):
        seen["upload"] = (path, name, path.read_bytes())

    monkeypatch.setattr(bk, "run_dump", fake_dump)
    monkeypatch.setattr(bk, "upload", fake_upload)
    msg = bk.backup(settings(), now=NOW)
    name = "postgres/maximo_agents-20261208T031507Z.dump"
    assert msg == f"Backup enviado: maximo-agents-backup/{name} (5 bytes)."
    assert seen["upload"][1:] == (name, b"PGDMP")
    assert not seen["out"].exists()


def test_backup_local_skips_upload(tmp_path, monkeypatch):
    monkeypatch.setattr(bk, "run_dump", lambda s, out: out.write_bytes(b"PGDMP") or 5)
    monkeypatch.setattr(bk, "upload", lambda *a: pytest.fail("não deve enviar"))
    msg = bk.backup(settings(oci_backup_bucket=""), local_dir=tmp_path, now=NOW)
    assert (tmp_path / "maximo_agents-20261208T031507Z.dump").read_bytes() == b"PGDMP"
    assert msg.startswith("Dump local:")


def test_main_returns_2_on_error(monkeypatch, capsys):
    monkeypatch.setattr(bk, "get_settings", lambda: settings(database_admin_url=SecretStr("")))
    assert bk.main([]) == 2
    assert "Erro: Set DATABASE_ADMIN_URL" in capsys.readouterr().err
