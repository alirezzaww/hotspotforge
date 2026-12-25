"""Render PostgreSQL schema using validated network settings."""

import argparse
import ipaddress
import json
import os

from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def render_schema(config):
    nas = ipaddress.IPv4Address(config["ROUTER_VPN_IP"])

    guest = ipaddress.IPv4Interface(
        config["GUEST_GATEWAY_CIDR"]
    ).network

    if nas.is_unspecified or nas.is_multicast:
        raise ValueError("Invalid NAS address")

    if nas in guest:
        raise ValueError("NAS overlaps guest subnet")

    source = (ROOT / "database/schema.sql").read_text()

    old_nas = "'192.0.2.6'::inet"
    old_guest = "'198.51.100.23/24'::inet"

    if source.count(old_nas) != 10:
        raise ValueError("Unexpected NAS reference count")

    if source.count(old_guest) != 1:
        raise ValueError("Unexpected guest subnet reference count")

    rendered = source.replace(
        old_nas,
        f"'{nas}'::inet"
    )

    rendered = rendered.replace(
        old_guest,
        f"'{guest}'::inet"
    )

    return rendered


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    config = json.loads(
        Path(args.config).read_text()
    )

    rendered = render_schema(config)

    output = Path(args.output)

    fd = os.open(
        output,
        os.O_WRONLY | os.O_CREAT | os.O_EXCL,
        0o600
    )

    with os.fdopen(fd, "w") as stream:
        stream.write(rendered)

    print("PASS: Database schema rendered")
    print("PASS: NAS identity configured")
    print("PASS: Guest subnet configured")
    print("Output:", output)


if __name__ == "__main__":
    main()
