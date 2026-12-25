import re
import stat
import tempfile
import shutil
from pathlib import Path

from routeros_config import validate

ROOT = Path(__file__).resolve().parents[1]

PATTERN = re.compile(r"\{\{([A-Z0-9_]+)\}\}")


def render(config, secrets, db_secrets, output):
    values = validate(config, secrets)

    # Current database schema supports one fixed NAS.
    if values["ROUTER_VPN_IP"] != "192.0.2.6":
        raise ValueError("Unsupported database NAS address")

    directory = Path(db_secrets)

    if directory.is_symlink():
        raise ValueError("Invalid secret directory")

    if stat.S_IMODE(directory.stat().st_mode) != 0o700:
        raise ValueError("Unsafe secret directory")

    password_file = (
        directory / "hotspotforge_radius.password"
    )

    if password_file.is_symlink():
        raise ValueError("Invalid password file")

    if not password_file.is_file():
        raise ValueError("Missing password file")

    if stat.S_IMODE(password_file.stat().st_mode) != 0o600:
        raise ValueError("Unsafe password permissions")

    password = password_file.read_text().strip()

    if not re.fullmatch(r"[a-f0-9]{64}", password):
        raise ValueError("Invalid database password")

    values["DB_RADIUS_PASSWORD"] = password

    files = {}

    for name in ("clients.conf", "sql.conf"):
        source = (
            ROOT / "deploy/freeradius"
            / (name + ".template")
        )

        content = source.read_text()

        required = set(PATTERN.findall(content))

        if required - values.keys():
            raise ValueError("Missing RADIUS parameter")

        result = PATTERN.sub(
            lambda match: values[match.group(1)],
            content
        )

        if "{{" in result or "}}" in result:
            raise ValueError("Unresolved placeholder")

        files[name] = result

    output = Path(output)

    if output.exists() or output.is_symlink():
        raise ValueError("Output already exists")

    output.parent.mkdir(parents=True, exist_ok=True)

    temporary = Path(tempfile.mkdtemp(
        prefix=".hf-radius-",
        dir=output.parent
    ))

    try:
        for name, content in files.items():
            target = temporary / name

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

    return list(files)
