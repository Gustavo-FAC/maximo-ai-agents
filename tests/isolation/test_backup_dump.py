"""Backup com pg_dump real: o dump tem todos os clientes, as policies de RLS e restaura."""

import shutil
import subprocess

import pytest
from pydantic import SecretStr

from maximo_agents.config.settings import Settings
from maximo_agents.db import backup as bk

from .conftest import ADMIN_URL, requires_db

pytestmark = [
    requires_db,
    pytest.mark.skipif(shutil.which("pg_restore") is None, reason="pg_restore not on PATH"),
]


def test_dump_has_every_tenant_and_rls(seeded, tmp_path):
    settings = Settings(_env_file=None, database_admin_url=SecretStr(ADMIN_URL))
    msg = bk.backup(settings, local_dir=tmp_path)
    dumps = list(tmp_path.glob("maximo_agents-*.dump"))
    assert len(dumps) == 1 and msg.startswith("Dump local:")
    assert dumps[0].read_bytes()[:5] == b"PGDMP"

    listing = subprocess.run(  # noqa: S603 (pg_restore do PATH, arquivo do teste)
        [shutil.which("pg_restore"), "--list", str(dumps[0])],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    for item in ("TABLE public tenants", "TABLE public users", "TABLE public audit_events"):
        assert item in listing
    assert "POLICY public tenants tenant_isolation" in listing
    assert "ROW SECURITY public users" in listing

    data = subprocess.run(  # noqa: S603
        [shutil.which("pg_restore"), "--data-only", "--table=tenants", "-f", "-", str(dumps[0])],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    assert "alfa" in data and "beta" in data
