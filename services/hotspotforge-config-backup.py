import argparse
import datetime as dt
import hashlib
import os
import tarfile
import tempfile
from pathlib import Path

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", required=True)
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    os.umask(0o077)

    source = Path(args.source)
    output = Path(args.output_dir)

    if not source.is_absolute() or source.is_symlink():
        raise ValueError("Invalid source")

    if not source.is_dir():
        raise ValueError("Source directory missing")

    if source.stat().st_uid != os.geteuid():
        raise ValueError("Incorrect source owner")

    if source.stat().st_mode & 0o077:
        raise ValueError("Source must be private")

    if not output.is_absolute() or output.is_symlink():
        raise ValueError("Invalid destination")

    if output.resolve().is_relative_to(source.resolve()):
        raise ValueError("Destination inside source")

    output.mkdir(mode=0o700, parents=True, exist_ok=True)

    if output.stat().st_uid != os.geteuid():
        raise ValueError("Incorrect destination owner")

    if output.stat().st_mode & 0o077:
        raise ValueError("Destination must be private")

    files = sorted(source.rglob("*"))

    if not files:
        raise ValueError("Empty configuration directory")

    for path in files:
        if path.is_symlink():
            raise ValueError("Symlink rejected")

        if not path.is_file() and not path.is_dir():
            raise ValueError("Unsupported file type")

    stamp = dt.datetime.now(dt.timezone.utc).strftime(
        "%Y%m%dT%H%M%S%fZ"
    )

    name = f"hotspotforge-config-{stamp}.tar.gz"

    with tempfile.TemporaryDirectory(dir=output) as tmp:
        archive = Path(tmp) / name

        with tarfile.open(archive, "w:gz") as tar:
            for path in files:
                tar.add(
                    path,
                    arcname=str(path.relative_to(source)),
                    recursive=False
                )

        archive.chmod(0o600)

        with tarfile.open(archive, "r:gz") as tar:
            assert len(tar.getmembers()) == len(files)

        digest = hashlib.sha256()

        with archive.open("rb") as stream:
            for chunk in iter(
                lambda: stream.read(1024 * 1024), b""
            ):
                digest.update(chunk)

        checksum = Path(tmp) / (name + ".sha256")
        checksum.write_text(
            f"{digest.hexdigest()}  {name}\n"
        )
        checksum.chmod(0o600)

        os.link(archive, output / name)

        try:
            os.link(checksum, output / checksum.name)
        except Exception:
            (output / name).unlink()
            raise

    print("PASS: Configuration backup created")
    print("PASS: Archive inventory verified")
    print("PASS: SHA256 checksum created")
    print("Files and directories:", len(files))

if __name__ == "__main__":
    main()
