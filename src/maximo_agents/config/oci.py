"""Autenticação nos serviços da OCI (Vault, Object Storage).

- ``config_file``: ``~/.oci/config`` com chave de API de um usuário (máquina de dev).
- ``instance_principal``: a própria VM, via dynamic group e policy (produção).
"""

import os

from maximo_agents.config.settings import OCI_AUTH_MODES, Settings


class OciConfigError(ValueError):
    """Configuração da OCI inválida (mensagem sem caminho de chave nem segredo)."""


def oci_client_kwargs(settings: Settings) -> dict:
    """Argumentos para criar qualquer cliente do SDK ``oci`` (``Client(**kwargs)``)."""
    import oci

    if settings.oci_auth not in OCI_AUTH_MODES:
        raise OciConfigError(f"OCI_AUTH must be one of: {', '.join(OCI_AUTH_MODES)}.")
    if settings.oci_auth == "instance_principal":
        signer = oci.auth.signers.InstancePrincipalsSecurityTokenSigner()
        return {"config": {"region": signer.region}, "signer": signer}
    path = os.path.expanduser(settings.oci_config_file)
    try:
        config = oci.config.from_file(path, settings.oci_config_profile)
        oci.config.validate_config(config)
    except Exception as e:  # sem detalhe: o arquivo tem caminho da chave privada
        raise OciConfigError(f"Invalid OCI config (profile {settings.oci_config_profile}).") from e
    return {"config": config}
