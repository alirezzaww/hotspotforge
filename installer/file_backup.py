import os
import stat
import shutil
import hashlib
from pathlib import Path


def checksum(path):
    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(65536), b""):
            digest.update(chunk)

    return digest.hexdigest()


class FileBackup:

    def __init__(self, root, destination):
        self.root = Path(root).resolve(strict=True)
        self.destination = Path(destination).absolute()

        if self.destination.is_symlink():
            raise ValueError("Symlink backup directory")

        self.destination.mkdir(
            mode=0o700,
            parents=False,
            exist_ok=False
        )

        self.records = {}

    def target(self, relative):
        relative = Path(relative)

        if (
            relative.is_absolute()
            or ".." in relative.parts
            or not relative.parts
        ):
            raise ValueError("Unsafe target")

        path = self.root / relative

        for parent in (path, *path.parents):
            if parent == self.root:
                break

            if parent.is_symlink():
                raise ValueError("Symlink rejected")

        if path.exists():
            info = path.stat()

            if not stat.S_ISREG(info.st_mode):
                raise ValueError("Not a regular file")

            if info.st_nlink != 1:
                raise ValueError("Hardlink rejected")

        return path

    def capture(self, relative):
        key = str(Path(relative))

        if key in self.records:
            raise ValueError("Target already captured")

        source = self.target(relative)

        if not source.exists():
            self.records[key] = None
            return

        info = source.stat()

        backup = self.destination / key
        backup.parent.mkdir(
            parents=True,
            exist_ok=True,
            mode=0o700
        )

        with backup.open("xb") as output:
            os.fchmod(output.fileno(), 0o600)

            with source.open("rb") as stream:
                shutil.copyfileobj(stream, output)

        digest = checksum(backup)

        if checksum(source) != digest:
            raise RuntimeError("Backup verification failed")

        self.records[key] = {
            "sha256": digest,
            "uid": info.st_uid,
            "gid": info.st_gid,
            "mode": stat.S_IMODE(info.st_mode),
        }

        print("BACKUP:", key)

    def restore(self, relative):
        key = str(Path(relative))

        if key not in self.records:
            raise ValueError("Target not captured")

        target = self.target(relative)
        record = self.records[key]

        if record is None:
            raise RuntimeError(
                "New file removal requires ownership verification"
            )

        backup = self.destination / key

        if backup.is_symlink() or not backup.is_file():
            raise RuntimeError("Invalid backup file")

        if checksum(backup) != record["sha256"]:
            raise RuntimeError("Backup checksum mismatch")

        import tempfile

        fd, name = tempfile.mkstemp(
            prefix=".hf-restore-",
            dir=target.parent
        )

        temporary = Path(name)

        try:
            with os.fdopen(fd, "wb") as output:
                with backup.open("rb") as stream:
                    shutil.copyfileobj(stream, output)

                output.flush()

                os.fchown(
                    output.fileno(),
                    record["uid"],
                    record["gid"]
                )

                os.fchmod(
                    output.fileno(),
                    record["mode"]
                )

                os.fsync(output.fileno())

            os.replace(temporary, target)

            if checksum(target) != record["sha256"]:
                raise RuntimeError("Restore verification failed")

        finally:
            temporary.unlink(missing_ok=True)

        print("RESTORED:", key)
