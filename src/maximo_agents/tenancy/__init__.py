"""Multi-cliente: contexto do cliente (sessão), cadastro e cofre.

- ``context``: ``TenantContext`` (regras, Maximo, LLM, limite, auditoria do cliente).
- ``resolve``: monta o contexto do cadastro (Postgres, RLS) e do OCI Vault.
- ``admin``: CLI do operador (migração, clientes, gerentes, chaves).
"""
