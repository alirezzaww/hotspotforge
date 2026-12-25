"""Portable configuration for HotspotForge recovery."""

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class RecoveryConfig:
    router_host: str
    router_ssh_user: str
    database_name: str
    database_user: str
    database_host: str
    database_port: int
    apply_enabled: bool


def load_config() -> RecoveryConfig:
    host = os.environ.get("HF_ROUTER_HOST", "").strip()
    user = os.environ.get("HF_ROUTER_SSH_USER", "").strip()

    if not host:
        raise ValueError("HF_ROUTER_HOST is required")
    if not user:
        raise ValueError("HF_ROUTER_SSH_USER is required")

    port = int(os.environ.get("HF_DB_PORT", "5432"))
    if not 1 <= port <= 65535:
        raise ValueError("HF_DB_PORT must be between 1 and 65535")

    return RecoveryConfig(
        router_host=host,
        router_ssh_user=user,
        database_name=os.environ.get("HF_DB_NAME", "hotspotforge"),
        database_user=os.environ.get("HF_DB_USER", "hotspotforge_recovery"),
        database_host=os.environ.get("HF_DB_HOST", "127.0.0.1"),
        database_port=port,
        apply_enabled=os.environ.get("HF_RECOVERY_APPLY", "false").lower()
        == "true",
    )
