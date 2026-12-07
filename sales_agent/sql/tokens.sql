CREATE TABLE IF NOT EXISTS app.tokens (
    token_hash text PRIMARY KEY,
    slug text NOT NULL REFERENCES public.tenants(slug),
    created_at timestamptz NOT NULL DEFAULT now()
);
GRANT SELECT (token_hash, slug), INSERT (token_hash, slug) ON app.tokens TO app_writer;
