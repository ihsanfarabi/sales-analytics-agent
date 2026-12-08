CREATE SCHEMA IF NOT EXISTS app;
REVOKE CREATE ON SCHEMA public FROM PUBLIC;

CREATE TABLE IF NOT EXISTS public.tenants (
    id smallint PRIMARY KEY,
    slug text NOT NULL UNIQUE,
    name text NOT NULL,
    db_role name NOT NULL UNIQUE,
    db_role_raw name NOT NULL UNIQUE,
    tenant_id smallint GENERATED ALWAYS AS (id) STORED NOT NULL
);

INSERT INTO public.tenants (id, slug, name, db_role, db_role_raw) VALUES
    (1, 'bangunan', 'Toko Bahan Bangunan', 't_bangunan', 't_bangunan_raw'),
    (2, 'distributor', 'Distributor Makanan', 't_distributor', 't_distributor_raw'),
    (3, 'kafe', 'Kafe', 't_kafe', 't_kafe_raw')
ON CONFLICT (id) DO NOTHING;

CREATE TABLE IF NOT EXISTS public.customers (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    name text NOT NULL, city text NOT NULL, note text NOT NULL DEFAULT '',
    UNIQUE (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS public.products (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    name text NOT NULL, category text NOT NULL, unit text NOT NULL,
    UNIQUE (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS public.invoices (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    number text NOT NULL, customer_id bigint NOT NULL, issue_date date NOT NULL, due_date date NOT NULL,
    status text NOT NULL CHECK (status IN ('draft','posted','void')),
    ppn_amount numeric(14,0) NOT NULL,
    UNIQUE (tenant_id, id), UNIQUE (tenant_id, number),
    FOREIGN KEY (tenant_id, customer_id) REFERENCES public.customers (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS public.invoice_lines (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    invoice_id bigint NOT NULL, product_id bigint NOT NULL,
    qty integer NOT NULL CHECK (qty > 0), unit_price numeric(14,0) NOT NULL, discount numeric(14,0) NOT NULL,
    FOREIGN KEY (tenant_id, invoice_id) REFERENCES public.invoices (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES public.products (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS public.credit_notes (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    invoice_id bigint NOT NULL, issue_date date NOT NULL, ppn_amount numeric(14,0) NOT NULL,
    UNIQUE (tenant_id, id),
    FOREIGN KEY (tenant_id, invoice_id) REFERENCES public.invoices (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS public.credit_note_lines (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    credit_note_id bigint NOT NULL, product_id bigint NOT NULL,
    qty integer NOT NULL CHECK (qty > 0), unit_price numeric(14,0) NOT NULL,
    FOREIGN KEY (tenant_id, credit_note_id) REFERENCES public.credit_notes (tenant_id, id),
    FOREIGN KEY (tenant_id, product_id) REFERENCES public.products (tenant_id, id)
);
CREATE TABLE IF NOT EXISTS public.payments (
    id bigint PRIMARY KEY, tenant_id smallint NOT NULL REFERENCES public.tenants,
    invoice_id bigint NOT NULL, paid_date date NOT NULL, amount numeric(14,0) NOT NULL,
    FOREIGN KEY (tenant_id, invoice_id) REFERENCES public.invoices (tenant_id, id)
);

ALTER TABLE public.tenants ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS own_tenant ON public.tenants;
CREATE POLICY own_tenant ON public.tenants FOR SELECT USING (current_user IN (db_role, db_role_raw));

DO $$
DECLARE
    tbl text;
    slug text;
    managed_roles text[] := ARRAY['app_writer'];
    role_name text;
    base_tables text[] := ARRAY['customers', 'products', 'invoices', 'invoice_lines',
                                'credit_notes', 'credit_note_lines', 'payments'];
BEGIN
    EXECUTE format('REVOKE TEMPORARY ON DATABASE %I FROM PUBLIC', current_database());
    FOREACH tbl IN ARRAY base_tables LOOP
        EXECUTE format('ALTER TABLE public.%I ENABLE ROW LEVEL SECURITY', tbl);
        EXECUTE format('DROP POLICY IF EXISTS own_tenant ON public.%I', tbl);
        EXECUTE format('CREATE POLICY own_tenant ON public.%I FOR SELECT USING
            (tenant_id = (SELECT id FROM public.tenants WHERE current_user IN (db_role, db_role_raw)))', tbl);
    END LOOP;

    FOREACH slug IN ARRAY ARRAY['bangunan','distributor','kafe'] LOOP
        FOREACH role_name IN ARRAY ARRAY['t_' || slug, 't_' || slug || '_raw'] LOOP
            IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = role_name) THEN
                EXECUTE format('CREATE ROLE %I LOGIN NOINHERIT', role_name);
            END IF;
            EXECUTE format('ALTER ROLE %I PASSWORD %L', role_name, current_setting('sales.setup_tenant_password'));
            managed_roles := array_append(managed_roles, role_name);
            EXECUTE format('ALTER ROLE %I SET default_transaction_read_only = on', role_name);
            EXECUTE format('GRANT SELECT ON public.tenants TO %I', role_name);
        END LOOP;
        FOREACH tbl IN ARRAY base_tables LOOP
            EXECUTE format('GRANT SELECT ON public.%I TO %I', tbl, 't_' || slug || '_raw');
        END LOOP;
    END LOOP;
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'app_writer') THEN
        CREATE ROLE app_writer LOGIN NOINHERIT;
    END IF;
    EXECUTE format('ALTER ROLE app_writer PASSWORD %L', current_setting('sales.setup_app_password'));
    SELECT rolname INTO role_name
    FROM pg_roles r
    WHERE r.rolname = ANY(managed_roles) AND (
        NOT r.rolcanlogin OR r.rolsuper OR r.rolbypassrls OR r.rolcreaterole OR r.rolcreatedb
        OR r.rolreplication OR r.rolinherit OR EXISTS (SELECT FROM pg_auth_members WHERE member = r.oid)
    ) LIMIT 1;
    IF FOUND THEN
        RAISE EXCEPTION 'Unsafe login role: %', role_name;
    END IF;
END $$;
GRANT USAGE ON SCHEMA app TO app_writer;

CREATE TABLE IF NOT EXISTS app.steps (
    id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    request_id uuid NOT NULL, kind text NOT NULL, payload jsonb NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);
GRANT INSERT (request_id, kind, payload) ON app.steps TO app_writer;
