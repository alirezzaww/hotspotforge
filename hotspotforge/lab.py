"""Offline preparation for an isolated PostgreSQL 14 integration lab.

This module never connects to a database or executes SQL.
"""
from pathlib import Path
import re

META = re.compile(r'^\\(restrict|unrestrict)\s+\S+\s*$', re.I)
OWNER = re.compile(r'(?im)(\bOWNER\s+TO\s+)postgres(\s*;)')
EXPECTED_ROLES = (
    'cafe_panel_api', 'cafe_panel_issue_owner', 'cafe_panel_owner',
    'cafe_panel_pilot', 'cafe_panel_preview', 'cafe_radius_auth',
    'cafe_radius_owner', 'cafe_radius_service', 'cafe_recovery_job',
    'cafe_recovery_owner', 'cafe_recovery_worker', 'cafe-nas-audit',
)

def prepare(source: str) -> tuple[str, dict]:
    lines = source.splitlines(keepends=True)
    meta = [line for line in lines if META.fullmatch(line.strip())]
    if len(meta) != 2 or not meta[0].lstrip().startswith('\\restrict ') or not meta[1].lstrip().startswith('\\unrestrict '):
        raise ValueError('Expected exactly one restrict/unrestrict pair; source changed')
    filtered = ''.join(line for line in lines if not META.fullmatch(line.strip()))
    transformed, count = OWNER.subn(r'\g<1>hf_lab_admin\2', filtered)
    if count != 29:
        raise ValueError(f'Expected 29 postgres ownership rewrites, found {count}; review source')
    if re.search(r'(?im)^\s*\\', transformed):
        raise ValueError('Unexpected psql meta-command remains')
    return transformed, {'removed_meta_commands': 2, 'rewritten_postgres_owners': count}

def prepare_file(source: Path, target: Path) -> dict:
    if source.resolve() == target.resolve():
        raise ValueError('Refusing to overwrite original SQL')
    sql, report = prepare(source.read_text())
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(sql)
    return report
