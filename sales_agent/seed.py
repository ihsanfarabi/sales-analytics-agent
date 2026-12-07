"""Siapkan skema dan isi basis data yang masih kosong dengan data demo."""

import os

import psycopg

from sales_agent.db import setup
from sales_agent.synth import generate, load


def seed_if_empty(admin: psycopg.Connection) -> bool:
    with admin.transaction():
        # Setiap transaksi penjualan bergantung pada pelanggan atau produk.
        admin.execute("LOCK TABLE public.customers, public.products IN SHARE ROW EXCLUSIVE MODE")
        occupied = admin.execute(
            "SELECT EXISTS (SELECT FROM public.customers) OR EXISTS (SELECT FROM public.products)"
        ).fetchone()[0]
        if occupied:
            return False
        load(admin, generate())
    return True


if __name__ == "__main__":
    url = os.environ["DATABASE_URL"]
    setup(url)
    with psycopg.connect(url) as conn:
        seeded = seed_if_empty(conn)
    print("Data demo sudah dimuat." if seeded else "Data yang sudah ada dipertahankan.")
