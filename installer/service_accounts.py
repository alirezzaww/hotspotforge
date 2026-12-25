import argparse
import grp
import pwd
import subprocess

ACCOUNTS = (
    "hotspotforge-panel",
    "hotspotforge-recovery",
    "hotspotforge-evidence",
    "hotspotforge-monitor",
    "hotspotforge-backup",
)

def commands():
    return [
        [
            "useradd",
            "--system",
            "--user-group",
            "--no-create-home",
            "--home-dir", "/nonexistent",
            "--shell", "/usr/sbin/nologin",
            name
        ]
        for name in ACCOUNTS
    ]

def check_conflicts():
    for name in ACCOUNTS:
        try:
            pwd.getpwnam(name)
        except KeyError:
            pass
        else:
            raise RuntimeError("Existing user: " + name)

        try:
            grp.getgrnam(name)
        except KeyError:
            pass
        else:
            raise RuntimeError("Existing group: " + name)

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    if not args.dry_run:
        parser.error("Live execution is not enabled")

    for command in commands():
        print(" ".join(command))

    print("PASS: Service account plan generated")
    print("PASS: No system users created")

if __name__ == "__main__":
    main()
