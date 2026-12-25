import argparse
import json
import os
import shutil
import tempfile
from pathlib import Path

from routeros_config import validate, SECRET_KEYS
from render_freeradius import render as render_module
from render_radius import render as render_site
from enable_radius_class import enable_class

ROOT = Path(__file__).resolve().parents[1]


def stage(config, secrets, db_secrets, queries, output):
    values = validate(config, secrets)

    output = Path(output)

    if output.exists() or output.is_symlink():
        raise ValueError("Output already exists")

    output.parent.mkdir(parents=True, exist_ok=True)

    temporary = Path(tempfile.mkdtemp(
        prefix=".hf-radius-stage-",
        dir=output.parent
    ))

    try:
        modules = temporary / "modules"

        render_module(
            config,
            secrets,
            db_secrets,
            modules
        )

        nas = values["ROUTER_VPN_IP"]
        server = values["RADIUS_SERVER_IP"]

        site_values = {
            "RADIUS_LISTEN_IP": server,
            "RADIUS_ACCOUNTING_LISTEN_IP": server,
            "NAS_IP": nas,
            "PACKET_SOURCE_IP": nas,
            "RECOVERY_CLIENT_IP": nas,
        }

        files = {
            "clients.conf":
                (modules / "clients.conf").read_text(),

            "sql.conf":
                (modules / "sql.conf").read_text(),

            "queries.conf":
                enable_class(Path(queries).read_text())
        }

        for name in ("auth.conf", "accounting.conf"):
            source = ROOT / "radius" / (name + ".template")

            files[name] = render_site(
                source.read_text(),
                site_values
            )

        shutil.rmtree(modules)

        for name, content in files.items():
            target = temporary / name

            fd = os.open(
                target,
                os.O_WRONLY | os.O_CREAT | os.O_EXCL,
                0o600
            )

            with os.fdopen(fd, "w") as handle:
                handle.write(content)

        temporary.rename(output)

    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
        raise

    return list(files)


def main():
    parser = argparse.ArgumentParser()

    for name in (
        "config",
        "db-secrets",
        "queries",
        "output"
    ):
        parser.add_argument("--" + name, required=True)

    args = parser.parse_args()

    config = json.loads(
        Path(args.config).read_text()
    )

    secrets = {
        key: os.environ.get("HF_" + key, "")
        for key in SECRET_KEYS
    }

    try:
        files = stage(
            config,
            secrets,
            args.db_secrets,
            args.queries,
            args.output
        )
    except Exception:
        print("ERROR: RADIUS staging failed")
        return 1

    for name in files:
        print("GENERATED:", name)

    print("PASS: FreeRADIUS deployment staged")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
