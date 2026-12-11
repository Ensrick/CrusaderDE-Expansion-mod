"""Throwaway history inventory for HISTORY_PURGE_PLAN.md (run against a --mirror clone, never the work tree).

Lists every path that ever existed in any ref, its distinct blob versions and their total size,
and the commits that add/modify/delete it. Writes inventory.json next to this file.
Usage: py -3 inventory.py <mirror.git>
"""
import collections
import json
import subprocess
import sys

repo = sys.argv[1]


def git(*args):
    return subprocess.run(['git', '-C', repo, *args], check=True, capture_output=True).stdout.decode('utf-8', 'replace')


sizes = {}
batch = subprocess.run(['git', '-C', repo, 'cat-file', '--batch-all-objects', '--batch-check=%(objectname) %(objecttype) %(objectsize) %(objectsize:disk)'],
                       check=True, capture_output=True).stdout.decode()
for line in batch.splitlines():
    oid, kind, size, disk = line.split()
    if kind == 'blob':
        sizes[oid] = (int(size), int(disk))

paths = collections.defaultdict(lambda: {'blobs': set(), 'commits': []})
log = git('log', '--all', '--raw', '--no-abbrev', '--no-renames', '--format=@@%H %ad %s', '--date=short')
commit = None
for line in log.splitlines():
    if line.startswith('@@'):
        commit = line[2:]
        continue
    if not line.startswith(':'):
        continue
    meta, path = line.split('\t', 1)
    parts = meta.split()
    new_oid, status = parts[3], parts[4]
    entry = paths[path]
    entry['commits'].append((commit.split()[0][:9], status))
    if status != 'D':
        entry['blobs'].add(new_oid)

out = []
for path, entry in paths.items():
    blobs = entry['blobs']
    out.append({
        'path': path,
        'versions': len(blobs),
        'bytes': sum(sizes.get(b, (0, 0))[0] for b in blobs),
        'packedBytes': sum(sizes.get(b, (0, 0))[1] for b in blobs),
        'commits': sorted({c for c, _ in entry['commits']}),
        'deleted': any(s == 'D' for _, s in entry['commits']),
    })
out.sort(key=lambda e: -e['packedBytes'])
with open('inventory.json', 'w', encoding='utf-8') as handle:
    json.dump(out, handle, indent=1)
print(len(out), 'paths;', sum(e['packedBytes'] for e in out), 'packed blob bytes')
