-- Cadastro multi-cliente com Row-Level Security.
--
-- A aplicação (maximo_agents_app) abre cada transação com
--     SELECT set_config('app.tenant_id', <cliente da sessão>, true)
-- e só enxerga linhas desse cliente. Sem o parâmetro, não enxerga nada.
-- O dono (maximo_agents_owner, CLI de admin) não passa pela RLS (sem FORCE).
-- Segredos nunca ficam aqui: só a referência (OCID) do segredo no OCI Vault.

CREATE FUNCTION app_tenant() RETURNS text
    LANGUAGE sql STABLE
    AS $$ SELECT nullif(current_setting('app.tenant_id', true), '') $$;

CREATE TABLE tenants (
    id                text PRIMARY KEY CHECK (id ~ '^[a-z][a-z0-9_]{1,39}$'),
    name              text NOT NULL CHECK (length(name) BETWEEN 1 AND 200),
    -- Rota do MCP Server do MAS do cliente.
    mcp_url           text NOT NULL CHECK (mcp_url ~ '^https://[^\s]+$'),
    -- Arquivo de regras em analysis/clients/<analysis_profile>.toml.
    analysis_profile  text NOT NULL CHECK (analysis_profile ~ '^[a-z][a-z0-9_]{1,39}$'),
    llm_provider      text NOT NULL,
    llm_model         text NOT NULL,
    llm_base_url      text NOT NULL DEFAULT '',
    -- OCID do segredo com a chave de LLM do cliente; NULL = chave da plataforma.
    llm_key_ref       text CHECK (llm_key_ref IS NULL OR llm_key_ref LIKE 'ocid1.vaultsecret.%'),
    -- Chamadas simultâneas ao Maximo do cliente.
    max_concurrency   integer NOT NULL DEFAULT 4 CHECK (max_concurrency BETWEEN 1 AND 32),
    active            boolean NOT NULL DEFAULT true,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE users (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    tenant_id       text NOT NULL REFERENCES tenants (id),
    -- Login único na plataforma: o portal acha o cliente pelo e-mail.
    email           text NOT NULL UNIQUE
                        CHECK (email = lower(email) AND email ~ '^[^@\s]+@[^@\s]+\.[^@\s]+$'),
    display_name    text NOT NULL CHECK (length(display_name) BETWEEN 1 AND 200),
    -- Usuário do Maximo dono da chave (as consultas herdam as permissões dele).
    maximo_user     text,
    -- OCID do segredo com a chave de API do Maximo deste gerente.
    maximo_key_ref  text CHECK (maximo_key_ref IS NULL OR maximo_key_ref LIKE 'ocid1.vaultsecret.%'),
    active          boolean NOT NULL DEFAULT true,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (tenant_id, id)
);

-- Auditoria das chamadas ao Maximo: nome da ferramenta e dos argumentos, sem valores
-- nem resposta (dado do cliente fica no Maximo).
CREATE TABLE audit_events (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    tenant_id       text NOT NULL REFERENCES tenants (id),
    user_id         uuid,
    at              timestamptz NOT NULL DEFAULT now(),
    kind            text NOT NULL CHECK (kind IN ('tool_call')),
    tool            text,
    argument_names  text[] NOT NULL DEFAULT '{}',
    ok              boolean NOT NULL,
    error           text,
    duration_ms     integer,
    -- O gerente precisa ser do mesmo cliente do evento.
    FOREIGN KEY (tenant_id, user_id) REFERENCES users (tenant_id, id)
);

CREATE INDEX users_tenant_idx ON users (tenant_id);
CREATE INDEX audit_events_tenant_at_idx ON audit_events (tenant_id, at);

ALTER TABLE tenants ENABLE ROW LEVEL SECURITY;
ALTER TABLE users ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_events ENABLE ROW LEVEL SECURITY;

CREATE POLICY tenant_isolation ON tenants
    USING (id = app_tenant());
CREATE POLICY tenant_isolation ON users
    USING (tenant_id = app_tenant())
    WITH CHECK (tenant_id = app_tenant());
CREATE POLICY tenant_isolation ON audit_events
    USING (tenant_id = app_tenant())
    WITH CHECK (tenant_id = app_tenant());

-- A aplicação lê o cadastro e grava auditoria; cadastro só pela CLI de admin.
REVOKE ALL ON tenants, users, audit_events FROM PUBLIC;
GRANT SELECT ON tenants, users TO maximo_agents_app;
GRANT SELECT, INSERT ON audit_events TO maximo_agents_app;
GRANT EXECUTE ON FUNCTION app_tenant() TO maximo_agents_app;
