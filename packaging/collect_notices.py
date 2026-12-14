"""Collect installed distribution metadata for review; not a legal clearance."""
from importlib.metadata import distributions
from pathlib import Path
import json
import shutil
import sys

root = Path(sys.argv[1]) / 'third_party_review'
root.mkdir(parents=True, exist_ok=True)
records = []
for dist in sorted(distributions(), key=lambda d: d.metadata.get('Name', '').lower()):
    name = dist.metadata.get('Name', 'unknown')
    folder = root / ''.join(c for c in name if c.isalnum() or c in '-_.')
    folder.mkdir(exist_ok=True)
    files = []
    for i, entry in enumerate(dist.files or []):
        if any(s in entry.name.lower() for s in ('license','licence','copying','notice','copyright')):
            path = dist.locate_file(entry)
            if path.is_file():
                dest = folder / f'{i}_{path.name}'
                shutil.copyfile(path, dest)
                files.append(str(entry))
    records.append({'name':name,'version':dist.version,'license':dist.metadata.get('License-Expression') or dist.metadata.get('License'), 'notice_files':files})
(root / 'installed_inventory.json').write_text(json.dumps(records,indent=2),encoding='utf-8')
(root / 'README.txt').write_text('Inventory of the build environment, not a verified list of bundled components. Audit actual binaries, Qt modules, source availability and license obligations before distribution.\n',encoding='utf-8')
