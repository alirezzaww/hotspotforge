"""PostgreSQL connection arguments for HotspotForge."""

import os


def connection_args():
    host = os.environ.get("HF_DB_HOST", "127.0.0.1")
    port = int(os.environ.get("HF_DB_PORT", "5432"))
    database = os.environ.get("HF_DB_NAME", "hotspotforge")
    user = os.environ.get("HF_DB_USER", "hotspotforge_recovery")

    if not 1 <= port <= 65535:
        raise ValueError("Invalid PostgreSQL port")

    return [
        "--host", host,
        "--port", str(port),
        "--username", user,
        "--dbname", database,
    ]
