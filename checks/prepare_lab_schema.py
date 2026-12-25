"""Create a lab-only SQL derivative. No DB access."""
from pathlib import Path
from hotspotforge.lab import prepare_file

root = Path(__file__).resolve().parents[1]
source = root / 'database/schema.sql'
target = root / 'lab/generated/schema-lab.sql'
report = prepare_file(source, target)
print(f'Generated {target.relative_to(root)}: {report}')
