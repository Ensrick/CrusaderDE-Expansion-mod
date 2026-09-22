"""Decode the installed .v container into the workspace; list Ranger dependencies."""
from pathlib import Path
import zipfile
import json

root = Path(__file__).resolve().parent
source = Path(r'C:/Program Files (x86)/Steam/steamapps/common/Stronghold Crusader 2/assets/assets.v')
output = root / 'output' / 'shc2-assets.zip'
table = bytes(i ^ 0x55 for i in range(256))
with source.open('rb') as src, output.open('wb') as dst:
    while chunk := src.read(1024 * 1024):
        dst.write(chunk.translate(table))
with zipfile.ZipFile(output) as archive:
    entries = archive.namelist()
    (root / 'output' / 'shc2-inventory.json').write_text(json.dumps(entries, indent=2), encoding='utf-8')
    for name in entries:
        if 'ranger' in name.lower():
            print(name, archive.getinfo(name).file_size)
