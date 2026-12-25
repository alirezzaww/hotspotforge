import os
import re
import stat
import tempfile
import subprocess
from pathlib import Path


def install_test_certificate(transaction, destination, hostname):
    if not Path("/.dockerenv").is_file():
        raise RuntimeError("Docker required")

    if os.environ.get("HF_E2E_TEST") != "1":
        raise RuntimeError("Test mode required")

    if os.geteuid() != 0:
        raise RuntimeError("Root required")

    if not re.fullmatch(
        r"[a-zA-Z0-9.-]{1,253}", hostname
    ):
        raise ValueError("Invalid hostname")

    root = Path(destination).resolve(strict=True)

    if root == Path("/"):
        raise RuntimeError("Production root blocked")

    directory = root / "etc/hotspotforge/tls"

    for parent in directory.parents:
        if parent.is_symlink():
            raise RuntimeError("Symlink rejected")

    if not directory.parent.is_dir():
        raise RuntimeError("Missing configuration directory")

    if directory.exists() or directory.is_symlink():
        raise RuntimeError("TLS directory already exists")

    created = {}

    def apply():
        directory.mkdir(mode=0o700)

        info = directory.stat()
        created["directory"] = (info.st_dev, info.st_ino)

        with tempfile.TemporaryDirectory(
            dir=directory
        ) as temporary:
            temp = Path(temporary)
            key = temp / "panel.key"
            cert = temp / "panel.crt"

            subprocess.run(
                [
                    "openssl", "req", "-x509",
                    "-newkey", "rsa:2048",
                    "-nodes", "-days", "1",
                    "-subj", "/CN=" + hostname,
                    "-addext",
                    "subjectAltName=DNS:" + hostname,
                    "-keyout", str(key),
                    "-out", str(cert)
                ],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
                check=True,
                timeout=60
            )

            for source, mode in (
                (key, 0o600),
                (cert, 0o644)
            ):
                source.chmod(mode)
                target = directory / source.name
                os.link(source, target)

                info = target.stat()
                created[target.name] = (
                    info.st_dev, info.st_ino
                )

        subprocess.run(
            [
                "openssl", "verify",
                "-CAfile", str(directory / "panel.crt"),
                "-verify_hostname", hostname,
                str(directory / "panel.crt")
            ],
            check=True,
            timeout=15
        )

        assert stat.S_IMODE(
            (directory / "panel.key").stat().st_mode
        ) == 0o600

    def undo():
        if "directory" not in created:
            return

        info = directory.lstat()

        if (info.st_dev, info.st_ino) != created["directory"]:
            raise RuntimeError("TLS directory changed")

        for name in ("panel.key", "panel.crt"):
            if name not in created:
                continue

            path = directory / name
            info = path.lstat()

            if (info.st_dev, info.st_ino) != created[name]:
                raise RuntimeError("Certificate file changed")

            path.unlink()

        directory.rmdir()

    transaction.execute(
        "TLS certificate",
        apply,
        undo
    )
