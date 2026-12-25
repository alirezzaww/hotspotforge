"""Offline, read-only PostgreSQL dump inventory. Not a SQL parser or installer."""
from collections import Counter
from pathlib import Path
import re

EXPECTED_SCHEMAS = {"cafe_accounting", "cafe_core", "cafe_migration", "cafe_panel", "cafe_radius", "cafe_recovery"}
ROLE_PATTERN = re.compile(r"\b(?:OWNER\s+TO|TO|FOR\s+ROLE)\s+([a-z_][a-z0-9_]*)", re.I)


def inspect_schema(sql: str) -> dict:
    schemas = re.findall(r"(?im)^\s*CREATE\s+SCHEMA\s+([a-z_][a-z0-9_]*)\s*;", sql)
    tables = re.findall(r"(?im)^\s*CREATE\s+TABLE\s+([a-z_][a-z0-9_.]*)\s*\(", sql)
    owners = Counter(re.findall(r"(?im)^\s*ALTER\s+[^;\n]+?\s+OWNER\s+TO\s+([a-z_][a-z0-9_]*)\s*;", sql))
    roles = sorted(set(ROLE_PATTERN.findall(sql)), key=str.lower)
    functions = []
    # Header-only inventory: body inspection and privileges still require human review.
    headers = list(re.finditer(r"(?im)^\s*CREATE\s+(?:OR\s+REPLACE\s+)?FUNCTION\s+([a-z_][a-z0-9_.]*)\s*\(", sql))
    for i, match in enumerate(headers):
        end = headers[i+1].start() if i+1 < len(headers) else len(sql)
        # Only header preceding the first AS dollar quote or DECLARE; avoid matching body content.
        region = sql[match.start():min(end,match.start()+900)]
        header = re.split(r"\bAS\s+\$|\bDECLARE\b", region, maxsplit=1, flags=re.I)[0]
        if re.search(r"\bSECURITY\s+DEFINER\b", header, re.I):
            path = re.search(r"\bSET\s+search_path\s+TO\s+([^\n]+)", header, re.I)
            functions.append({"name": match.group(1), "line": sql.count("\n",0,match.start())+1,
                              "search_path_declared": bool(path),
                              "search_path": path.group(1).strip() if path else None})
    warnings = []
    if set(schemas) != EXPECTED_SCHEMAS: warnings.append("Unexpected schema inventory; review dump manually")
    if owners.get("postgres",0): warnings.append("Objects owned by postgres: review SECURITY DEFINER and least privilege")
    if any(not f["search_path_declared"] for f in functions): warnings.append("SECURITY DEFINER without explicit search_path")
    if "\\restrict" in sql or "\\unrestrict" in sql: warnings.append("pg_dump psql meta-commands present; not generic SQL")
    if not re.search(r"(?im)^\s*CREATE\s+ROLE\b",sql): warnings.append("No CREATE ROLE statements; fresh database needs reviewed role provisioning")
    warnings.append("Regex inventory only; does not validate SQL, grants, RLS or runtime dependencies")
    return {"schemas":schemas,"tables":tables,"roles_referenced":roles,
            "owners":dict(sorted(owners.items())),"security_definer_functions":functions,
            "warnings":warnings,"safe_to_bootstrap":False}


def inspect_file(path: Path) -> dict:
    return inspect_schema(path.read_text(encoding="utf-8"))
