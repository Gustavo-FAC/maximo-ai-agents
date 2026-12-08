"""Segredos no OCI Vault, com cache curto em memória.

O banco guarda só a referência (OCID do segredo); o valor fica no Vault e só passa por
memória. Nenhuma mensagem de erro leva valor de segredo.

Autenticação (OCI_AUTH):
- ``config_file``: ~/.oci/config (máquina de desenvolvimento, usuário com API key).
- ``instance_principal``: a própria VM, via dynamic group e policy (produção).

Permissões mínimas: a aplicação precisa de ``read secret-bundles``; criar e trocar
segredos (CLI de admin) precisa de ``manage secret-family`` e ``use keys``.
"""

import asyncio
import base64
import itertools
import os
import time
from collections.abc import Callable
from typing import Protocol

from pydantic import SecretStr

from maximo_agents.config.settings import OCI_AUTH_MODES, Settings

OCID_PREFIX = "ocid1.vaultsecret."


class VaultError(RuntimeError):
    """Falha ao ler ou gravar segredo. A mensagem nunca contém o valor."""


class SecretStore(Protocol):
    async def get(self, ref: str) -> SecretStr: ...

    async def create(self, name: str, value: SecretStr, description: str) -> str:
        """Cria o segredo e devolve a referência para guardar no banco."""
        ...

    async def update(self, ref: str, value: SecretStr) -> None:
        """Nova versão do segredo (troca de chave)."""
        ...


def _require_value(value: SecretStr) -> str:
    raw = value.get_secret_value()
    if not raw or raw != raw.strip():
        raise VaultError("Secret value is empty or has leading/trailing spaces.")
    return raw


class MemorySecretStore:
    """Cofre em memória, só para testes."""

    def __init__(self, prefix: str = f"{OCID_PREFIX}test.") -> None:
        self._values: dict[str, str] = {}
        self._ids = itertools.count(1)
        self._prefix = prefix
        self.reads = 0

    async def get(self, ref: str) -> SecretStr:
        self.reads += 1
        if ref not in self._values:
            raise VaultError("Secret not found.")
        return SecretStr(self._values[ref])

    async def create(self, name: str, value: SecretStr, description: str) -> str:
        ref = f"{self._prefix}{next(self._ids)}"
        self._values[ref] = _require_value(value)
        return ref

    async def update(self, ref: str, value: SecretStr) -> None:
        if ref not in self._values:
            raise VaultError("Secret not found.")
        self._values[ref] = _require_value(value)


class CachedSecretStore:
    """Guarda o valor lido por ``ttl_seconds`` para não ir ao Vault a cada pergunta."""

    def __init__(
        self,
        inner: SecretStore,
        ttl_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._inner = inner
        self._ttl = ttl_seconds
        self._clock = clock
        self._cache: dict[str, tuple[float, SecretStr]] = {}

    async def get(self, ref: str) -> SecretStr:
        now = self._clock()
        hit = self._cache.get(ref)
        if hit is not None and now - hit[0] < self._ttl:
            return hit[1]
        value = await self._inner.get(ref)
        self._cache[ref] = (now, value)
        return value

    async def create(self, name: str, value: SecretStr, description: str) -> str:
        return await self._inner.create(name, value, description)

    async def update(self, ref: str, value: SecretStr) -> None:
        await self._inner.update(ref, value)
        self._cache.pop(ref, None)


class OciVaultStore:
    """OCI Vault (serviços Secrets para ler e Vaults para gravar)."""

    def __init__(self, settings: Settings) -> None:
        if settings.oci_auth not in OCI_AUTH_MODES:
            raise VaultError(f"OCI_AUTH must be one of: {', '.join(OCI_AUTH_MODES)}.")
        self._settings = settings
        self._clients: dict[str, object] = {}

    def _client_kwargs(self) -> dict:
        import oci

        if self._settings.oci_auth == "instance_principal":
            signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
            return {"config": {"region": signer.region}, "signer": signer}
        path = os.path.expanduser(self._settings.oci_config_file)
        try:
            config = oci.config.from_file(path, self._settings.oci_config_profile)
            oci.config.validate_config(config)
        except Exception as e:  # sem detalhe: o arquivo tem caminho da chave privada
            raise VaultError(
                f"Invalid OCI config (profile {self._settings.oci_config_profile})."
            ) from e
        return {"config": config}

    def _client(self, kind: str):
        if kind not in self._clients:
            from oci.secrets import SecretsClient
            from oci.vault import VaultsClient

            cls = {"secrets": SecretsClient, "vaults": VaultsClient}[kind]
            self._clients[kind] = cls(**self._client_kwargs())
        return self._clients[kind]

    async def get(self, ref: str) -> SecretStr:
        _check_ocid(ref)
        response = await self._run(
            "read", lambda: self._client("secrets").get_secret_bundle(secret_id=ref)
        )
        content = response.data.secret_bundle_content.content
        return SecretStr(base64.b64decode(content).decode("utf-8"))

    async def create(self, name: str, value: SecretStr, description: str) -> str:
        from oci.vault.models import Base64SecretContentDetails, CreateSecretDetails

        s = self._settings
        if not (s.oci_compartment_id and s.oci_vault_id and s.oci_key_id):
            raise VaultError(
                "Set OCI_COMPARTMENT_ID, OCI_VAULT_ID and OCI_KEY_ID to create secrets."
            )
        details = CreateSecretDetails(
            compartment_id=s.oci_compartment_id,
            vault_id=s.oci_vault_id,
            key_id=s.oci_key_id,
            secret_name=name,
            description=description,
            secret_content=Base64SecretContentDetails(
                content_type="BASE64", content=_b64(value), stage="CURRENT"
            ),
        )
        response = await self._run("create", lambda: self._client("vaults").create_secret(details))
        return response.data.id

    async def update(self, ref: str, value: SecretStr) -> None:
        from oci.vault.models import Base64SecretContentDetails, UpdateSecretDetails

        _check_ocid(ref)
        details = UpdateSecretDetails(
            secret_content=Base64SecretContentDetails(
                content_type="BASE64", content=_b64(value), stage="CURRENT"
            )
        )
        await self._run("update", lambda: self._client("vaults").update_secret(ref, details))

    @staticmethod
    async def _run(action: str, call):
        import oci

        try:
            return await asyncio.to_thread(call)
        except VaultError:
            raise
        except oci.exceptions.ServiceError as e:
            raise VaultError(f"Vault {action} failed (HTTP {e.status}, {e.code}).") from None
        except Exception as e:
            raise VaultError(f"Vault {action} failed ({type(e).__name__}).") from None


def _check_ocid(ref: str) -> None:
    if not ref.startswith(OCID_PREFIX):
        raise VaultError("Secret reference is not an OCI Vault secret OCID.")


def _b64(value: SecretStr) -> str:
    return base64.b64encode(_require_value(value).encode("utf-8")).decode("ascii")


def create_secret_store(settings: Settings) -> SecretStore:
    return CachedSecretStore(OciVaultStore(settings), settings.secret_cache_seconds)
