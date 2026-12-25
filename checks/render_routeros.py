import argparse
import json
import os
import re
import sys
import tempfile
import shutil
from pathlib import Path

from routeros_config import validate, SECRET_KEYS


ROOT = Path(__file__).resolve().parents[1]
TEMPLATES = ROOT / "routeros"

ORDER = (
    "01-base",
    "02-network",
    "06-ipsec",
    "06-vpn",
    "06-vpn-firewall",
    "04-firewall",
    "03-wireless",
    "05-hotspot",
    "radius-integration",
    "07-optimization",
)

PATTERN = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def render(config, secrets, output):
    values = validate(config, secrets)

    expected = {
        name + ".rsc.template"
        for name in ORDER
    }

    actual = {
        p.name
        for p in TEMPLATES.glob("*.rsc.template")
    }

    if expected != actual:
        raise ValueError("Template inventory mismatch")

    rendered = {}
    used = set()

    for index, name in enumerate(ORDER, 1):
        source = TEMPLATES / (name + ".rsc.template")
        content = source.read_text()

        required = set(PATTERN.findall(content))
        used.update(required)

        if required - values.keys():
            raise ValueError("Missing template parameters")

        result = PATTERN.sub(
            lambda match: values[match.group(1)],
            content
        )

        if "{{" in result or "}}" in result:
            raise ValueError("Unresolved placeholder")

        filename = f"{index:02d}-{name}.rsc"
        rendered[filename] = result

    if used != set(values):
        raise ValueError("Parameter inventory mismatch")

    output = Path(output)

    if output.exists() or output.is_symlink():
        raise ValueError("Output directory already exists")

    output.parent.mkdir(parents=True, exist_ok=True)

    temporary = Path(tempfile.mkdtemp(
        prefix=".hf-render-",
        dir=output.parent
    ))

    try:
        for name, content in rendered.items():
            target = temporary / name
            target.touch(mode=0o600, exist_ok=False)
            target.write_text(content)

        manifest = temporary / "IMPORT_ORDER.txt"
        manifest.touch(mode=0o600, exist_ok=False)

        manifest.write_text(
            "DEVELOPMENT CONFIGURATION\n"
            "Do not import into an existing live router.\n"
            "Hardware validation is pending.\n"
            "Files contain confidential credentials.\n\n"
            + "\n".join(rendered)
            + "\n"
        )

        temporary.rename(output)

    except Exception:
        shutil.rmtree(temporary, ignore_errors=True)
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

        files = render(
            config,
            secrets,
            args.output
        )

    except Exception:
        print(
            "ERROR: Configuration generation failed. "
            "Check configuration, secrets and output path.",
            file=sys.stderr
        )
        return 1

    print("PASS: Configuration validated")

    for name in files:
        print("GENERATED:", name)

    print("PASS: No unresolved placeholders")
    print("PASS: Private output files created")
    print("PASS: Import order generated")

    return 0


if __name__ == "__main__":
    sys.exit(main())
