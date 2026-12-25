"""Portable RouterOS SSH command builder."""

import os
import ipaddress
from pathlib import Path


def ssh_target():
    host = os.environ.get("HF_ROUTER_HOST", "").strip()
    user = os.environ.get("HF_ROUTER_SSH_USER", "").strip()

    if not host or not user:
        raise ValueError("Router SSH configuration is missing")

    if any(c.isspace() for c in host + user):
        raise ValueError("Invalid SSH target")

    if host.startswith("-") or user.startswith("-"):
        raise ValueError("Invalid SSH target")

    return f"{user}@{host}"


def ssh_command(router_command):
    if not isinstance(router_command, str) or not router_command:
        raise ValueError("RouterOS command is required")

    command = [
        "ssh",
        "-n",
        "-F", "/dev/null",
        "-o", "BatchMode=yes",
        "-o", "IdentitiesOnly=yes",
        "-o", "StrictHostKeyChecking=yes",
        "-o", "ClearAllForwardings=yes",
        "-o", "ConnectTimeout=10",
    ]

    key = os.environ.get("HF_ROUTER_SSH_KEY", "").strip()
    known_hosts = os.environ.get("HF_ROUTER_KNOWN_HOSTS", "").strip()
    bind_address = os.environ.get("HF_ROUTER_BIND_ADDRESS", "").strip()

    if key:
        command += ["-i", str(Path(key).expanduser())]

    if known_hosts:
        command += [
            "-o", f"UserKnownHostsFile={Path(known_hosts).expanduser()}"
        ]

    if bind_address:
        ipaddress.ip_address(bind_address)
        command += ["-b", bind_address]

    command += [
        ssh_target(),
        router_command,
    ]

    return command
