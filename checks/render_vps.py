import argparse
import json
import os
import re
import sys
import shutil
import tempfile
from pathlib import Path

from routeros_config import validate, SECRET_KEYS

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT))
from services.vpn_guard_policy import render_restore

PATTERN = re.compile(r"\{\{([A-Z0-9_]+)\}\}")

FILES = {
    "vpn/ipsec.conf.template":
        "vpn/ipsec.conf",

    "vpn/ipsec.secrets.template":
        "vpn/ipsec.secrets",

    "vpn/xl2tpd.conf.template":
        "vpn/xl2tpd.conf",

    "vpn/options.hotspotforge.template":
        "vpn/options.hotspotforge",

    "vpn/chap-secrets.template":
        "vpn/chap-secrets",

}


def render(config, secrets, output):
    values = validate(config, secrets)
    rendered = {}

    for source, destination in FILES.items():
        content = (ROOT / "deploy" / source).read_text()

        required = set(PATTERN.findall(content))

        if required - values.keys():
            raise ValueError("Missing VPS parameters")

        result = PATTERN.sub(
            lambda match: values[match.group(1)],
            content
        )

        if "{{" in result or "}}" in result:
            raise ValueError("Unresolved VPS placeholder")

        rendered[destination] = result

    rendered["firewall/vpn-guard.rules"] = render_restore(
        values["ROUTER_VPN_IP"],
        values["RADIUS_SERVER_IP"]
    )

    output = Path(output)

    if output.exists() or output.is_symlink():
        raise ValueError("Output directory already exists")

    output.parent.mkdir(parents=True, exist_ok=True)

    temporary = Path(tempfile.mkdtemp(
        prefix=".hf-vps-",
        dir=output.parent
    ))

    try:
        for name, content in rendered.items():
            target = temporary / name

            target.parent.mkdir(
                mode=0o700,
                parents=True,
                exist_ok=True
            )

            target.touch(
                mode=0o600,
                exist_ok=False
            )

            target.write_text(content)

        temporary.rename(output)

    except Exception:
        shutil.rmtree(
            temporary,
            ignore_errors=True
        )
        raise

    return list(rendered)


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    try:
        config = json.loads(
            Path(args.config).read_text()
        )

        secrets = {
            key: os.environ.get("HF_" + key, "")
            for key in SECRET_KEYS
        }

        files = render(config, secrets, args.output)

    except Exception:
        print(
            "ERROR: VPS configuration generation failed",
            file=sys.stderr
        )
        return 1

    for name in files:
        print("GENERATED:", name)

    print("PASS: VPS configuration generated")
    print("PASS: No services installed or started")

    return 0


if __name__ == "__main__":
    sys.exit(main())
