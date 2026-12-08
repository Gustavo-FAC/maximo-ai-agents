import asyncio
import base64
from types import SimpleNamespace

import oci
import pytest
from pydantic import SecretStr

from maximo_agents.config.settings import Settings
from maximo_agents.vault import CachedSecretStore, MemorySecretStore, OciVaultStore, VaultError

SECRET = "chave-secreta-123"  # noqa: S105 (valor falso de teste)
OCID = "ocid1.vaultsecret.oc1.sa-saopaulo-1.abc"


def settings(**values) -> Settings:
    return Settings(_env_file=None, **values)


def test_memoria_cria_le_e_troca():
    store = MemorySecretStore()
    ref = asyncio.run(store.create("n", SecretStr(SECRET), "d"))
    assert ref.startswith("ocid1.vaultsecret.")
    assert asyncio.run(store.get(ref)).get_secret_value() == SECRET
    asyncio.run(store.update(ref, SecretStr("nova")))
    assert asyncio.run(store.get(ref)).get_secret_value() == "nova"
    with pytest.raises(VaultError):
        asyncio.run(store.get("ocid1.vaultsecret.nao-existe"))


@pytest.mark.parametrize("value", ["", "   ", " com-espaco", "com-espaco "])
def test_valor_vazio_ou_com_espaco_e_recusado(value):
    with pytest.raises(VaultError):
        asyncio.run(MemorySecretStore().create("n", SecretStr(value), "d"))


def test_cache_respeita_validade_e_troca():
    inner = MemorySecretStore()
    ref = asyncio.run(inner.create("n", SecretStr(SECRET), "d"))
    now = [0.0]
    store = CachedSecretStore(inner, ttl_seconds=300, clock=lambda: now[0])
    asyncio.run(store.get(ref))
    now[0] = 299
    asyncio.run(store.get(ref))
    assert inner.reads == 1
    now[0] = 300
    asyncio.run(store.get(ref))
    assert inner.reads == 2
    asyncio.run(store.update(ref, SecretStr("nova")))
    assert asyncio.run(store.get(ref)).get_secret_value() == "nova"
    assert inner.reads == 3


class FakeSecrets:
    def __init__(self, error=None):
        self.error = error
        self.calls = []

    def get_secret_bundle(self, secret_id):
        self.calls.append(secret_id)
        if self.error:
            raise self.error
        content = base64.b64encode(SECRET.encode()).decode()
        return SimpleNamespace(
            data=SimpleNamespace(secret_bundle_content=SimpleNamespace(content=content))
        )


class FakeVaults:
    def __init__(self):
        self.created = []
        self.updated = []

    def create_secret(self, details):
        self.created.append(details)
        return SimpleNamespace(data=SimpleNamespace(id=OCID))

    def update_secret(self, secret_id, details):
        self.updated.append((secret_id, details))


def oci_store(**values) -> OciVaultStore:
    store = OciVaultStore(settings(**values))
    store._clients = {"secrets": FakeSecrets(), "vaults": FakeVaults()}
    return store


def test_oci_le_e_decodifica():
    store = oci_store()
    assert asyncio.run(store.get(OCID)).get_secret_value() == SECRET
    assert store._clients["secrets"].calls == [OCID]


def test_oci_recusa_referencia_que_nao_e_ocid():
    with pytest.raises(VaultError, match="OCID"):
        asyncio.run(oci_store().get("mem:1"))


def test_oci_erro_do_servico_sem_detalhe():
    store = oci_store()
    error = oci.exceptions.ServiceError(404, "NotAuthorizedOrNotFound", {}, f"secret {SECRET}")
    store._clients["secrets"] = FakeSecrets(error=error)
    with pytest.raises(VaultError) as raised:
        asyncio.run(store.get(OCID))
    assert "404" in str(raised.value)
    assert SECRET not in str(raised.value)
    assert raised.value.__cause__ is None


def test_oci_cria_com_vault_chave_e_compartimento():
    store = oci_store(
        oci_compartment_id="ocid1.compartment.x",
        oci_vault_id="ocid1.vault.x",
        oci_key_id="ocid1.key.x",
    )
    assert asyncio.run(store.create("nome", SecretStr(SECRET), "desc")) == OCID
    details = store._clients["vaults"].created[0]
    assert details.vault_id == "ocid1.vault.x"
    assert details.secret_name == "nome"  # noqa: S105 (nome, não valor)
    assert base64.b64decode(details.secret_content.content).decode() == SECRET


def test_oci_criar_sem_configuracao():
    with pytest.raises(VaultError, match="OCI_VAULT_ID"):
        asyncio.run(oci_store().create("n", SecretStr(SECRET), "d"))


def test_oci_troca_versao():
    store = oci_store()
    asyncio.run(store.update(OCID, SecretStr(SECRET)))
    secret_id, details = store._clients["vaults"].updated[0]
    assert secret_id == OCID
    assert details.secret_content.stage == "CURRENT"


def test_oci_auth_invalido():
    with pytest.raises(VaultError, match="OCI_AUTH"):
        OciVaultStore(settings(oci_auth="senha"))


def test_oci_config_inexistente_sem_detalhe(tmp_path):
    store = OciVaultStore(settings(oci_config_file=str(tmp_path / "nao-existe")))
    with pytest.raises(VaultError, match="Invalid OCI config"):
        asyncio.run(store.get(OCID))
