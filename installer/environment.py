import os
import json
import ipaddress
from pathlib import Path
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]

SERVICES = (
    "vpn-guard",
    "backup",
    "evidence",
    "monitor",
    "recovery",
)

def prepare(config):
    nas = str(ipaddress.IPv4Address(
        config["ROUTER_VPN_IP"]
    ))

    radius = str(ipaddress.IPv4Address(
        config["RADIUS_SERVER_IP"]
    ))

    timezone = config["TIMEZONE"]
    ZoneInfo(timezone)

    replacements = {
        "HF_ROUTER_HOST": nas,
        "HF_ROUTER_VPN_IP": nas,
        "HF_RADIUS_SERVER_IP": radius,
        "HF_ROUTER_TIMEZONE": timezone,
        "HF_RECOVERY_APPLY": "false",
    }

    files = {}

    for service in SERVICES:
        template = (
            ROOT / "deploy/environment"
            / (service + ".env.example")
        )

        lines = []

        for line in template.read_text().splitlines():
            key, separator, value = line.partition("=")

            if separator and key in replacements:
                value = replacements[key]
                line = key + "=" + value

            lines.append(line)

        files[service + ".env"] = (
            "\n".join(lines) + "\n"
        )

    return files

def stage(config_path, destination):
    config = json.loads(
        Path(config_path).read_text()
    )

    files = prepare(config)

    destination = Path(destination)
    destination.mkdir(mode=0o700, exist_ok=False)

    for name, content in files.items():
        fd = os.open(
            destination / name,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600
        )

        with os.fdopen(fd, "w") as stream:
            stream.write(content)

        print("PASS:", name)

    print("PASS: Service environment generated")
