"""Commit and push every graphic this project created (output/), in batches GitHub accepts.

Author direction 2026-12-16: all created art goes on the public GitHub repo. Excluded on purpose:
donor game extractions (source-assets/, vendor/, .deps/, the extracted-game zips), donor source
formats (.dds .tga .gr2 .blend .fbx .max), audio, and any file over 95 MB (GitHub refuses 100 MB).

py -3 scripts/publish-created-art.py [--dry-run]
"""
import subprocess, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
KEEP = {'.png', '.gif', '.webp', '.jpg', '.jpeg', '.webm', '.mp4', '.json'}
SKIP_DIRS = {'backups', 'dist', 'ranger-audio', 'hobilar-audio', 'hobilar-gr2-importer', 'purge-audit',
             # Raw third-party downloads (CGTrader terms forbid raw redistribution) and decoded donor textures.
             'shield-source-v1', 'sword-source-v1', '2d-sources-v1', 'local-source'}
SKIP_FILES = {'normal-rgba-decoded.png', 'kite-shield-original-review.png'}
LIMIT, BATCH = 95 * 2**20, 1200 * 2**20
TRAILER = ('\n\nCo-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>\n'
           'Claude-Session: https://claude.ai/code/session_01TgMEYtNo5KduqSJyV1NUpg\n')


def git(*args, **kw):
    return subprocess.run(['git', '-C', str(ROOT), *args], check=True, **kw)


def main():
    dry = '--dry-run' in sys.argv
    tracked = set(git('ls-files', '-z', 'output', capture_output=True).stdout.decode().split('\0'))
    files = []
    for path in sorted((ROOT / 'output').rglob('*')):
        rel = path.relative_to(ROOT).as_posix()
        parts = rel.split('/')
        if (not path.is_file() or path.is_symlink() or path.suffix.lower() not in KEEP
                or SKIP_DIRS & set(parts) or rel in tracked or path.name in SKIP_FILES or 'voice' in parts[1].lower()):
            continue
        size = path.stat().st_size
        if size <= LIMIT:
            files.append((rel, size))
    total = sum(s for _, s in files)
    print(f'{len(files)} files, {total / 2**30:.2f} GiB', flush=True)
    if dry:
        return
    batch, size, n = [], 0, 0
    for i, (rel, s) in enumerate(files + [(None, 0)]):
        if rel is not None:
            batch.append(rel)
            size += s
        if batch and (rel is None or size >= BATCH):
            n += 1
            spec = ROOT / '.git' / 'publish-art-batch.txt'
            spec.write_text('\n'.join(batch) + '\n', encoding='utf-8')
            git('add', '-f', '--pathspec-from-file', str(spec))
            first = batch[0].split('/')[1]
            git('commit', '-q', '-m', f'art: created graphics, batch {n} ({first} ..., {len(batch)} files)' + TRAILER)
            git('push', '-q', 'github', 'HEAD:dev')
            print(f'batch {n}: {len(batch)} files, {size / 2**20:.0f} MiB pushed', flush=True)
            batch, size = [], 0
    git('push', '-q', 'github', 'HEAD:main')
    print('done; main updated', flush=True)


if __name__ == '__main__':
    main()
