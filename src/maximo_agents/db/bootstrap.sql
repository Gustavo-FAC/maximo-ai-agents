-- Rodar UMA vez por servidor Postgres, como superusuário (postgres):
--     psql -U postgres -f src/maximo_agents/db/bootstrap.sql
-- Depois definir as senhas sem deixá-las no histórico do shell:
--     psql -U postgres -c "\password maximo_agents_owner"
--     psql -U postgres -c "\password maximo_agents_app"
--
-- Papéis:
--   maximo_agents_owner  dono do banco e das tabelas; migração e CLI de admin
--                        (DATABASE_ADMIN_URL). Dono não passa pela RLS.
--   maximo_agents_app    aplicação (DATABASE_URL); sujeito à RLS, sem BYPASSRLS,
--                        só os GRANTs das migrações.

CREATE ROLE maximo_agents_owner LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;
CREATE ROLE maximo_agents_app LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS;

CREATE DATABASE maximo_agents OWNER maximo_agents_owner ENCODING 'UTF8' TEMPLATE template0;

\connect maximo_agents
REVOKE ALL ON SCHEMA public FROM PUBLIC;
ALTER SCHEMA public OWNER TO maximo_agents_owner;
GRANT USAGE ON SCHEMA public TO maximo_agents_app;
