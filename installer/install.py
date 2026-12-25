import argparse
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def main():
    parser = argparse.ArgumentParser(
        description="HotspotForge Ubuntu Installer"
    )

    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()

    if args.dry_run == args.apply:
        parser.error("Choose exactly one installation mode")

    plan = json.loads(
        (ROOT / "installer/install-plan.json").read_text()
    )

    if args.apply:
        print("BLOCKED: System installation not enabled yet")
        return 1

    print("HotspotForge Installation Plan")
    print("Target:", plan["target"])
    print("Mode: DRY RUN")

    for index, phase in enumerate(plan["phases"], 1):
        print(f"{index:02d}. {phase}")

    print("PASS: Installation plan generated")
    print("PASS: No system changes performed")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
