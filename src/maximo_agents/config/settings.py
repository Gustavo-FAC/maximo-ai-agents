"""Configurações da aplicação, lidas de variáveis de ambiente ou do arquivo .env.

Dois modos:
- Desenvolvimento (um cliente): TENANT_ID, MAXIMO_MCP_URL, MAXIMO_API_KEY e LLM_* do .env.
- Multi-cliente: cadastro no Postgres (DATABASE_URL) e chaves no OCI Vault (OCI_*).
"""

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

OCI_AUTH_MODES = ("config_file", "instance_principal")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Chave da plataforma (Claude), usada pelos clientes sem chave própria de LLM.
    anthropic_api_key: SecretStr = SecretStr("")
    tenant_id: str = "itambe"

    # LLM (gateway em maximo_agents.llm): provedor e modelo vêm só da configuração.
    llm_provider: str = ""
    llm_model: str = ""
    llm_base_url: str = ""
    # None = não envia (padrão do provedor). Modelos Claude recentes recusam valor fixo.
    llm_temperature: float | None = None
    llm_max_tokens: int = 4096
    llm_timeout_seconds: float = 120.0
    maximo_mcp_url: str = ""
    maximo_api_key: SecretStr = SecretStr("")

    # Banco (multi-cliente). DATABASE_URL: papel da aplicação, sujeito a RLS.
    # DATABASE_ADMIN_URL: papel dono das tabelas, só para migração e CLI de admin.
    database_url: SecretStr = SecretStr("")
    database_admin_url: SecretStr = SecretStr("")

    # OCI Vault. config_file (máquina de dev, ~/.oci/config) ou instance_principal (VM).
    oci_auth: str = "config_file"
    oci_config_file: str = "~/.oci/config"
    oci_config_profile: str = "DEFAULT"
    # Só para criar ou trocar segredos (CLI de admin); a leitura usa o OCID do segredo.
    oci_compartment_id: str = ""
    oci_vault_id: str = ""
    oci_key_id: str = ""
    # Tempo que um segredo lido fica em memória (troca de chave vale após esse tempo).
    secret_cache_seconds: int = 300
    # Bucket do Object Storage para o backup do banco (python -m maximo_agents.db.backup).
    oci_backup_bucket: str = ""


def get_settings() -> Settings:
    return Settings()
