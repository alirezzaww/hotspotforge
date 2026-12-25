"""Offline example validator. Prints no secret values."""
import argparse
from pathlib import Path
from hotspotforge.config import ConfigError, load


def main():
    parser = argparse.ArgumentParser(description="Validate a HotspotForge config offline")
    parser.add_argument("file", type=Path)
    parser.add_argument("--allow-placeholders", action="store_true", help="For bundled examples only")
    args = parser.parse_args()
    try:
        settings = load(args.file, allow_placeholders=args.allow_placeholders)
    except (ConfigError, OSError, UnicodeError) as exc:
        # Avoid echoing raw file contents or sensitive parser values.
        print(f"FAIL: {type(exc).__name__}")
        return 1
    print(f"PASS: config structure valid (DB port {settings.db_port}, interval {settings.accounting_interval_seconds}s)")
    print("NOTE: reference services do not consume this configuration")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
