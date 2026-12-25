import json
import platform
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    manifest = json.loads(
        (ROOT / "deploy/component-manifest.json").read_text()
    )

    missing = [
        item["source"]
        for item in manifest.values()
        if item["source"]
        and not (ROOT / item["source"]).exists()
    ]

    print("Platform:", platform.system())
    print("Architecture:", platform.machine())
    print("Python:", platform.python_version())
    print("Target: Ubuntu 22.04 LTS")
    print("Components:", len(manifest))
    print("Free disk GB:", round(shutil.disk_usage(ROOT).free / 1e9, 2))
    print("Docker:", bool(shutil.which("docker")))
    print("Missing components:", missing)

    if missing or sys.version_info < (3, 10):
        return 1

    print("PASS: Repository preflight")
    print("PASS: No system changes performed")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
