CREATE TABLE IF NOT EXISTS app.tokens (
    token_hash text PRIMARY KEY,
    slug text NOT NULL REFERENCES public.tenants(slug),
    created_at timestamptz NOT NULL DEFAULT now()
);
-- Token lama mendapat masa berlaku 30 hari sejak kolom ini ditambahkan.
ALTER TABLE app.tokens ADD COLUMN IF NOT EXISTS expires_at timestamptz NOT NULL DEFAULT now() + interval '30 days';
GRANT SELECT (token_hash, slug, expires_at), INSERT (token_hash, slug, expires_at), DELETE ON app.tokens TO app_writer;
