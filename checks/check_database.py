#!/usr/bin/env python3
"""Offline schema report only. Never connects to PostgreSQL."""
import argparse
import json
from pathlib import Path
from hotspotforge.db_audit import inspect_file


def main():
    p = argparse.ArgumentParser(description="Read-only offline database snapshot audit")
    p.add_argument("--schema", type=Path, default=Path("database/schema.sql"))
    args = p.parse_args()
    result = inspect_file(args.schema)
    print(json.dumps(result, indent=2))
    print("\nOffline audit completed; no database was accessed.")

if __name__ == "__main__":
    main()
