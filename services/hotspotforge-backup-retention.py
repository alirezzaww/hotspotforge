#!/usr/bin/env python3

"""Safe retention of verified HotspotForge database backups."""

import argparse
import datetime as dt
import hashlib
import os
import pathlib
import re
import stat

PATTERN = re.compile(
    r"hotspotforge-(\d{8}T\d{12}Z)\.dump"
)


def private_file(path):
    if path.is_symlink():
        return False

    info = path.stat()

    return (
        stat.S_ISREG(info.st_mode)
        and info.st_uid == os.geteuid()
        and info.st_mode & 0o077 == 0
    )


def verified(path):
    checksum = path.with_suffix(".dump.sha256")

    if not checksum.exists():
        return False

    if not private_file(path) or not private_file(checksum):
        return False

    fields = checksum.read_text().split()

    if len(fields) != 2 or fields[1] != path.name:
        return False

    digest = hashlib.sha256()

    with path.open("rb") as stream:
        for chunk in iter(
            lambda: stream.read(1024 * 1024), b""
        ):
            digest.update(chunk)

    return digest.hexdigest() == fields[0]


def candidates(directory, now, days=30, minimum=7):
    backups = []

    for path in directory.iterdir():
        match = PATTERN.fullmatch(path.name)

        if not match:
            continue

        try:
            stamp = dt.datetime.strptime(
                match.group(1),
                "%Y%m%dT%H%M%S%fZ"
            ).replace(tzinfo=dt.timezone.utc)

            if stamp <= now and verified(path):
                backups.append((stamp, path))

        except (OSError, ValueError):
            continue

    backups.sort(reverse=True)

    cutoff = now - dt.timedelta(days=days)

    return [
        path
        for stamp, path in backups[minimum:]
        if stamp < cutoff
    ]


def main():
    parser = argparse.ArgumentParser()

    parser.add_argument("--output-dir", required=True)
    parser.add_argument("--apply", action="store_true")

    args = parser.parse_args()

    directory = pathlib.Path(args.output_dir)

    if (
        not directory.is_absolute()
        or directory.is_symlink()
        or not directory.is_dir()
    ):
        raise ValueError("Invalid backup directory")

    info = directory.stat()

    if (
        info.st_uid != os.geteuid()
        or info.st_mode & 0o077
    ):
        raise ValueError("Unsafe backup directory")

    if args.apply:
        raise ValueError(
            "Automatic deletion disabled pending deployment review"
        )

    expired = candidates(
        directory,
        dt.datetime.now(dt.timezone.utc)
    )

    for path in expired:
        print("PREVIEW: Eligible for retention:", path.name)

    print("Eligible backups:", len(expired))
    print("PREVIEW: No files deleted")


if __name__ == "__main__":
    main()
