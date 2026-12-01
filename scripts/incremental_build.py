import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path


SCHEMA = 1


def digest(path):
    result = hashlib.sha256()
    with path.open('rb') as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b''):
            result.update(chunk)
    return result.hexdigest()


def tracked_files(root):
    names = subprocess.check_output(
        ['git', 'ls-files', '--recurse-submodules', '-z'], cwd=root
    ).decode('utf-8').split('\0')
    for name in names:
        if not name:
            continue
        path = root / name
        if not path.resolve().is_relative_to(root) or path.is_symlink():
            raise ValueError('Source file must stay inside the checkout')
        if path.is_file():
            yield name, path


def snapshot(root, manifest):
    files = {}
    for name, path in tracked_files(root):
        info = path.stat()
        files[name] = [info.st_size, info.st_mtime_ns, digest(path)]
    manifest.write_text(json.dumps({
        'schema': SCHEMA, 'root': str(root), 'files': files
    }), encoding='utf-8')
    return len(files)


def restore(root, manifest):
    saved = json.loads(manifest.read_text(encoding='utf-8'))
    if saved['schema'] != SCHEMA or saved['root'] != str(root):
        raise ValueError('Incompatible build snapshot')
    unchanged = changed = 0
    for name, path in tracked_files(root):
        info = path.stat()
        previous = saved['files'].get(name)
        if previous and previous[0] == info.st_size and previous[2] == digest(path):
            os.utime(path, ns=(info.st_atime_ns, previous[1]))
            unchanged += 1
        else:
            os.utime(path, None)
            changed += 1
    return unchanged, changed


def cache_key(root):
    compiler = shutil.which('cl.exe')
    if not compiler:
        raise RuntimeError('MSVC x64 environment is required')
    parts = [
        'release-msvc-no-symbols-no-lto-v1', str(root), digest(Path(compiler)),
        os.environ['ImageVersion'], os.environ['VCToolsVersion'],
        os.environ['SDK'], os.environ['TG_API_ID'], os.environ['TG_API_HASH'],
    ]
    return hashlib.sha256('\0'.join(parts).encode()).hexdigest()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=['key', 'snapshot', 'restore'])
    parser.add_argument('root', type=Path)
    parser.add_argument('manifest', type=Path, nargs='?')
    args = parser.parse_args()
    root = args.root.resolve(strict=True)
    if args.command == 'key':
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('key=' + cache_key(root) + '\n')
    elif args.command == 'snapshot':
        print('Recorded source fingerprints:', snapshot(root, args.manifest))
    else:
        unchanged, changed = restore(root, args.manifest)
        print('Unchanged source timestamps restored:', unchanged)
        print('Changed or new sources kept fresh:', changed)


if __name__ == '__main__':
    main()
