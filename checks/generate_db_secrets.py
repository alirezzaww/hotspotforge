import argparse
import secrets
import os
from pathlib import Path

ACCOUNTS = (
    "hotspotforge_radius",
    "hotspotforge_panel",
    "hotspotforge_recovery",
    "hotspotforge_evidence",
    "hotspotforge_backup",
)


def generate(output):
    output = Path(output)

    if output.exists() or output.is_symlink():
        raise ValueError("Output already exists")

    output.mkdir(mode=0o700)

    for account in ACCOUNTS:
        target = output / (account + ".password")

        fd = os.open(
            target,
            os.O_WRONLY | os.O_CREAT | os.O_EXCL,
            0o600
        )

        with os.fdopen(fd, "w") as handle:
            handle.write(secrets.token_hex(32) + "\n")

    return len(ACCOUNTS)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    count = generate(args.output)

    print("PASS:", count, "independent secrets generated")
    print("PASS: Secrets not displayed")


if __name__ == "__main__":
    main()
