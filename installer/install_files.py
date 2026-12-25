import os
import json
import stat
import tempfile
import shutil
from pathlib import Path

from ownership_inventory import expected_inventory
from production_preflight import inspect_targets
from file_backup import FileBackup, checksum
from transaction import InstallationTransaction


def install_files(bundle, root, backup_dir, approved=None,
                  before_install=None, apply_ownership=False, transaction=None):

    bundle = Path(bundle).resolve(strict=True)
    root = Path(root).resolve(strict=True)

    if root == Path("/"):
        raise RuntimeError("Live installation not enabled")

    if bundle.is_relative_to(root) or root.is_relative_to(bundle):
        raise ValueError("Overlapping deployment paths")

    approved = set(approved or ())

    expected = expected_inventory()

    manifest = bundle / "deployment-manifest.json"

    if manifest.is_symlink() or not manifest.is_file():
        raise ValueError("Invalid deployment manifest")

    if json.loads(manifest.read_text()) != expected:
        raise ValueError("Unexpected deployment inventory")

    report = inspect_targets(root)

    if report["conflicts"]:
        raise RuntimeError("Deployment target conflicts")

    if set(report["package_files"]) - approved:
        raise RuntimeError("Existing files not approved")

    for name in expected:
        source = bundle / name

        if (
            source.is_symlink()
            or not source.is_file()
            or not source.resolve().is_relative_to(bundle)
            or source.stat().st_nlink != 1
        ):
            raise ValueError("Invalid source: " + name)

        for parent in source.parents:
            if parent == bundle:
                break
            if parent.is_symlink():
                raise ValueError("Symlink source ancestor")

    owners = {}

    if apply_ownership:
        import pwd
        import platform

        if platform.system() != "Linux":
            raise RuntimeError("Linux required")

        if os.geteuid() != 0:
            raise RuntimeError("Root required")

        for name, metadata in expected.items():
            account = pwd.getpwnam(metadata["owner"])

            owners[name] = (
                account.pw_uid,
                account.pw_gid
            )

    backup = FileBackup(root, backup_dir)

    for name in expected:
        backup.capture(name)

    owns_transaction = transaction is None

    tx = (
        InstallationTransaction()
        if owns_transaction
        else transaction
    )

    if tx.state != "open":
        raise RuntimeError("Transaction is not open")

    def install_one(name):
        source = bundle / name
        target = backup.target(name)
        record = backup.records[name]

        created_dirs = []
        installed = {}

        def apply():
            if before_install is not None:
                before_install(name)

            if record is None:
                if target.exists() or target.is_symlink():
                    raise RuntimeError("New target already exists")
            else:
                if checksum(target) != record["sha256"]:
                    raise RuntimeError("Original file changed")

            missing = []
            parent = target.parent

            while not parent.exists():
                missing.append(parent)
                parent = parent.parent

            for directory in reversed(missing):
                directory.mkdir(mode=0o755)
                created_dirs.append(directory)

            fd, temporary = tempfile.mkstemp(
                prefix=".hf-install-",
                dir=target.parent
            )

            temporary = Path(temporary)

            try:
                with os.fdopen(fd, "wb") as stream:
                    with source.open("rb") as original:
                        shutil.copyfileobj(original, stream)

                    stream.flush()

                    if apply_ownership:
                        os.fchown(
                            stream.fileno(),
                            *owners[name]
                        )

                    os.fchmod(
                        stream.fileno(),
                        int(expected[name]["mode"], 8)
                    )

                    os.fsync(stream.fileno())

                info = temporary.stat()

                identity = (
                    info.st_dev,
                    info.st_ino,
                    checksum(temporary)
                )

                if record is None:
                    os.link(temporary, target)
                else:
                    os.replace(temporary, target)

                installed["identity"] = identity

            finally:
                temporary.unlink(missing_ok=True)

            if checksum(target) != checksum(source):
                raise RuntimeError("Installed file mismatch")

        def undo():
            if "identity" in installed:
                current = backup.target(name)
                info = current.stat()

                identity = (
                    info.st_dev,
                    info.st_ino,
                    checksum(current)
                )

                if identity != installed["identity"]:
                    raise RuntimeError("Installed file changed")

                if record is None:
                    current.unlink()
                else:
                    backup.restore(name)

            for directory in reversed(created_dirs):
                directory.rmdir()

        tx.execute(name, apply, undo)

    for name in expected:
        install_one(name)

    if owns_transaction:
        tx.commit()

    return len(expected)
