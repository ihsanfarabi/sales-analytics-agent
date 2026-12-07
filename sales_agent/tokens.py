import argparse
import hashlib
import secrets

from sales_agent.db import TENANTS, app_conn


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def issue(slug: str) -> str:
    if slug not in TENANTS:
        raise ValueError("Tenant tidak dikenal.")
    token = secrets.token_urlsafe(32)
    with app_conn() as conn:
        conn.execute("INSERT INTO app.tokens (token_hash, slug) VALUES (%s, %s)", (_digest(token), slug))
    return token


def verify(token: str) -> str | None:
    with app_conn() as conn:
        row = conn.execute("SELECT slug FROM app.tokens WHERE token_hash = %s", (_digest(token),)).fetchone()
    return row[0] if row else None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Buat token akses untuk satu usaha.")
    parser.add_argument("slug", choices=TENANTS)
    print(issue(parser.parse_args().slug))
