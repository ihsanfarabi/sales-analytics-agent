import argparse
import hashlib
import secrets

from sales_agent.db import TENANTS, app_conn


def _digest(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


DEFAULT_DAYS = 30
MAX_DAYS = 365


def issue(slug: str, days: int = DEFAULT_DAYS) -> str:
    if slug not in TENANTS:
        raise ValueError("Tenant tidak dikenal.")
    if not 1 <= days <= MAX_DAYS:
        raise ValueError(f"Masa berlaku token harus 1 sampai {MAX_DAYS} hari.")
    token = secrets.token_urlsafe(32)
    with app_conn() as conn:
        conn.execute(
            "INSERT INTO app.tokens (token_hash, slug, expires_at) VALUES (%s, %s, now() + make_interval(days => %s))",
            (_digest(token), slug, days),
        )
    return token


def verify(token: str) -> str | None:
    with app_conn() as conn:
        row = conn.execute(
            "SELECT slug FROM app.tokens WHERE token_hash = %s AND expires_at > now()", (_digest(token),)
        ).fetchone()
    return row[0] if row else None


def revoke_all(slug: str) -> int:
    """Cabut semua token satu usaha dan kembalikan jumlah token yang dihapus."""
    with app_conn() as conn:
        return conn.execute("DELETE FROM app.tokens WHERE slug = %s", (slug,)).rowcount


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Buat atau cabut token akses untuk satu usaha.")
    parser.add_argument("slug", choices=TENANTS)
    parser.add_argument("--days", type=int, default=DEFAULT_DAYS, help="masa berlaku token baru dalam hari")
    parser.add_argument("--revoke-all", action="store_true", help="cabut semua token usaha ini")
    args = parser.parse_args()
    if args.revoke_all:
        print(f"{revoke_all(args.slug)} token dicabut.")
    else:
        print(issue(args.slug, args.days))
