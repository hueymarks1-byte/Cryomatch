"""Unactivated V6.6 synthetic staging connection probe. No writes or secrets in source."""
import os
from pathlib import Path

def read_totals():
    """Connect only using a dedicated reader, verified TLS and explicit credentials."""
    import psycopg
    host = os.environ["CRYO_DB_HOST"]
    user = os.environ["CRYO_DB_USER"]
    password = os.environ["CRYO_DB_PASSWORD"]
    cert = Path(os.environ["CRYO_DB_CA_PATH"])
    if not host.endswith(".pooler.supabase.com") or not user.startswith("cryomatch_reader.") or not cert.is_file():
        raise ValueError("Invalid staging configuration")
    with psycopg.connect(host=host, port=5432, dbname="postgres", user=user,
                         password=password, sslmode="verify-full",
                         sslrootcert=str(cert), connect_timeout=5,
                         options="-c statement_timeout=5000") as conn:
        with conn.cursor() as cur:
            cur.execute("SET TRANSACTION READ ONLY")
            cur.execute("SELECT current_user")
            if cur.fetchone()[0] != "cryomatch_reader":
                raise ValueError("Unexpected database role")
            cur.execute("SELECT invoiced_cents, received_cents FROM cryo_stage.totals")
            row = cur.fetchone()
            if row is None:
                raise ValueError("Missing staging totals")
            return {"mode": "synthetic", "invoiced_cents": int(row[0]), "received_cents": int(row[1])}
