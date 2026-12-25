"""Offline, stdlib-only validation of HotspotForge configuration examples.

This module does NOT configure the reference PHP/RADIUS/systemd components.
It never connects to a server or writes secrets.
"""
from dataclasses import dataclass
from ipaddress import ip_address
from pathlib import Path
import re

KEYS = frozenset({
    "DB_HOST", "DB_PORT", "DB_NAME", "DB_USER", "DB_PASSWORD",
    "RADIUS_LISTEN_IP", "NAS_IP", "RADIUS_SHARED_SECRET",
    "ACCOUNTING_INTERVAL_SECONDS",
})
REQUIRED = KEYS
PLACEHOLDER = re.compile(r"(?i)(REPLACE_WITH|CHANGEME|YOUR_SECRET|EXAMPLE_SECRET)")
NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")

class ConfigError(ValueError):
    """Invalid or unsafe configuration."""

@dataclass(frozen=True)
class Settings:
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    radius_listen_ip: str
    nas_ip: str
    accounting_interval_seconds: int
    # Deliberately omit credentials from the printable object.


def parse_env(text: str) -> dict[str, str]:
    """Parse a deliberately restricted KEY=VALUE format, not a shell script."""
    values: dict[str, str] = {}
    for number, raw in enumerate(text.splitlines(), 1):
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            raise ConfigError(f"line {number}: expected KEY=VALUE")
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if not NAME.fullmatch(key) or key not in KEYS:
            raise ConfigError(f"line {number}: unsupported configuration key")
        if key in values:
            raise ConfigError(f"line {number}: duplicate key {key}")
        if not value or value.startswith(('"', "'")) or "$" in value or "`" in value:
            raise ConfigError(f"line {number}: unsupported or empty value for {key}")
        values[key] = value
    return values


def validate(values: dict[str, str], *, allow_placeholders: bool = False) -> Settings:
    missing = REQUIRED - values.keys()
    extra = values.keys() - KEYS
    if missing or extra:
        raise ConfigError(f"missing keys: {', '.join(sorted(missing))}; unknown keys: {', '.join(sorted(extra))}")
    for key in ("DB_PASSWORD", "RADIUS_SHARED_SECRET"):
        if not values[key] or (not allow_placeholders and PLACEHOLDER.search(values[key])):
            raise ConfigError(f"{key} is missing or is a placeholder")
    try:
        port = int(values["DB_PORT"])
        interval = int(values["ACCOUNTING_INTERVAL_SECONDS"])
        ip_address(values["RADIUS_LISTEN_IP"])
        ip_address(values["NAS_IP"])
    except ValueError as exc:
        raise ConfigError("invalid port, interval, or IP address") from exc
    if not 1 <= port <= 65535:
        raise ConfigError("DB_PORT must be between 1 and 65535")
    if not 60 <= interval <= 3600:
        raise ConfigError("ACCOUNTING_INTERVAL_SECONDS must be between 60 and 3600")
    for key in ("DB_HOST", "DB_NAME", "DB_USER"):
        if not values[key] or any(c.isspace() for c in values[key]):
            raise ConfigError(f"invalid {key}")
    return Settings(values["DB_HOST"], port, values["DB_NAME"], values["DB_USER"],
                    values["RADIUS_LISTEN_IP"], values["NAS_IP"], interval)


def load(path: Path, *, allow_placeholders: bool = False) -> Settings:
    return validate(parse_env(path.read_text(encoding="utf-8")), allow_placeholders=allow_placeholders)
