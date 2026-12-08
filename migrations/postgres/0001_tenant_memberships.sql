-- Apply once with a database administrator on the target PostgreSQL database.
-- Grant the deployed application login membership in data_agent_authz_reader
-- separately; never use the database owner/superuser as the runtime login.

BEGIN;

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'data_agent_reader') THEN
        CREATE ROLE data_agent_reader
            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'data_agent_authz_reader') THEN
        CREATE ROLE data_agent_authz_reader
            NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
    END IF;
END
$$;

CREATE SCHEMA IF NOT EXISTS authz;

CREATE TABLE IF NOT EXISTS authz.tenant_memberships (
    subject_ref TEXT NOT NULL,
    tenant_ref TEXT NOT NULL,
    scope TEXT NOT NULL,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    valid_until TIMESTAMPTZ NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (subject_ref, tenant_ref, scope),
    CONSTRAINT tenant_memberships_scope_nonempty CHECK (length(trim(scope)) > 0)
);

CREATE INDEX IF NOT EXISTS tenant_memberships_lookup_idx
    ON authz.tenant_memberships (subject_ref, tenant_ref)
    WHERE is_active = TRUE;

REVOKE ALL ON SCHEMA authz FROM PUBLIC;
REVOKE ALL ON authz.tenant_memberships FROM PUBLIC;
GRANT USAGE ON SCHEMA authz TO data_agent_authz_reader;
GRANT SELECT ON authz.tenant_memberships TO data_agent_authz_reader;

ALTER TABLE authz.tenant_memberships ENABLE ROW LEVEL SECURITY;
ALTER TABLE authz.tenant_memberships FORCE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS membership_subject_self_read ON authz.tenant_memberships;
CREATE POLICY membership_subject_self_read
    ON authz.tenant_memberships
    FOR SELECT
    TO data_agent_authz_reader
    USING (subject_ref = current_setting('app.subject_ref', TRUE));

COMMIT;
