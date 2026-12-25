import argparse
import os
import re
import shutil
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def validate_hostname(value):
    if len(value) > 253:
        raise ValueError("Invalid hostname length")

    labels = value.split(".")

    if len(labels) < 2:
        raise ValueError("Expected a fully qualified hostname")

    for label in labels:
        if not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?",
            label
        ):
            raise ValueError("Invalid hostname")

    return value.lower()


def validate_path(value):
    if not re.fullmatch(r"/[A-Za-z0-9_./-]+", value):
        raise ValueError("Invalid absolute TLS path")

    if ".." in value.split("/"):
        raise ValueError("Path traversal is not allowed")

    return value


def render(hostname, certificate, private_key, output):
    values = {
        "PANEL_HOSTNAME": validate_hostname(hostname),
        "TLS_CERTIFICATE": validate_path(certificate),
        "TLS_PRIVATE_KEY": validate_path(private_key),
    }

    if certificate == private_key:
        raise ValueError("Certificate and key must be separate")

    output = Path(output)

    if output.exists() or output.is_symlink():
        raise FileExistsError(output)

    templates = {
        "nginx.conf":
            ROOT / "deploy/nginx/hotspotforge.conf.template",
        "php-fpm.conf":
            ROOT / "deploy/php-fpm/hotspotforge.conf.template",
    }

    output.parent.mkdir(parents=True, exist_ok=True)

    staging = Path(tempfile.mkdtemp(
        prefix=".hf-nginx-",
        dir=output.parent
    ))

    try:
        for name, template in templates.items():
            content = template.read_text()

            for key, value in values.items():
                content = content.replace(
                    "{{" + key + "}}", value
                )

            if "{{" in content or "}}" in content:
                raise ValueError(
                    f"Unresolved placeholder: {name}"
                )

            target = staging / name
            target.write_text(content)
            target.chmod(0o600)

        if output.exists() or output.is_symlink():
            raise FileExistsError(output)

        os.rename(staging, output)

    except Exception:
        shutil.rmtree(staging, ignore_errors=True)
        raise

    print("PASS: Nginx configuration rendered")
    print("PASS: PHP-FPM configuration rendered")
    print(f"Output: {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    parser.add_argument("--hostname", required=True)
    parser.add_argument("--certificate", required=True)
    parser.add_argument("--private-key", required=True)
    parser.add_argument("--output", required=True)

    args = parser.parse_args()

    render(
        args.hostname,
        args.certificate,
        args.private_key,
        args.output
    )
