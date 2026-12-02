import argparse
import hashlib
import json
import os
import shutil
import subprocess
from pathlib import Path


SCHEMA = 2


def select_existing_cache(caches, prefix, ref):
    candidates = [entry for entry in caches
                  if entry.get('ref') == ref
                  and entry.get('key', '').startswith(prefix)
                  and not any(c in entry['key'] for c in '\r\n')]
    return max(candidates, key=lambda entry: entry['created_at'])['key'] if candidates else None


def existing_cache_key(prefix):
    repository = os.environ['GITHUB_REPOSITORY']
    pages = json.loads(subprocess.check_output([
        'gh', 'api', '--paginate', '--slurp',
        'repos/' + repository + '/actions/caches?per_page=100',
    ], text=True))
    entries = [entry for page in pages for entry in page['actions_caches']]
    return select_existing_cache(entries, prefix, os.environ['GITHUB_REF'])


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
        if not path.parent.resolve().is_relative_to(root):
            raise ValueError('Source parent must stay inside the checkout: ' + name)
        if path.is_symlink():
            yield name, path
        elif not path.resolve().is_relative_to(root):
            raise ValueError('Source file must stay inside the checkout: ' + name)
        elif path.is_file():
            yield name, path


def snapshot(root, manifest):
    files = {}
    links = {}
    for name, path in tracked_files(root):
        if path.is_symlink():
            links[name] = os.readlink(path)
            continue
        info = path.stat()
        files[name] = [info.st_size, info.st_mtime_ns, digest(path)]
    manifest.write_text(json.dumps({
        'schema': SCHEMA, 'root': str(root), 'files': files, 'links': links
    }), encoding='utf-8')
    return len(files) + len(links)


def restore(root, manifest, with_mode=False):
    saved = json.loads(manifest.read_text(encoding='utf-8'))
    if saved['schema'] != SCHEMA or saved['root'] != str(root):
        raise ValueError('Incompatible build snapshot')
    unchanged = changed = 0
    current = set()
    links = {}
    modified = set()
    for name, path in tracked_files(root):
        if path.is_symlink():
            links[name] = os.readlink(path)
            continue
        current.add(name)
        info = path.stat()
        previous = saved['files'].get(name)
        if previous and previous[0] == info.st_size and previous[2] == digest(path):
            os.utime(path, ns=(info.st_atime_ns, previous[1]))
            unchanged += 1
        else:
            os.utime(path, None)
            changed += 1
            modified.add(name)
    modified.update(set(saved['files']) - current)
    portable_objects = links == saved['links'] and all(
        name.startswith('Telegram/SourceFiles/')
        and Path(name).suffix.lower() in ('.cpp', '.cc', '.c')
        for name in modified)
    if with_mode:
        return unchanged, changed, portable_objects
    return unchanged, changed


def discard_generated_build(root):
    target = root / 'out'
    if target.resolve() != target or target.parent != root:
        raise ValueError('Build directory must stay inside the checkout')
    if target.exists():
        attributes = getattr(os.lstat(target), 'st_file_attributes', 0)
        if target.is_symlink() or attributes & 0x400:
            raise ValueError('Build directory cannot be a reparse point')
        shutil.rmtree(target)
    target.mkdir()
    if os.name == 'nt':
        subprocess.run(['compact.exe', '/c', '/q', str(target)], check=True,
                       creationflags=subprocess.CREATE_NO_WINDOW)


def cache_key(root):
    compiler = shutil.which('cl.exe')
    if not compiler:
        raise RuntimeError('MSVC x64 environment is required')
    parts = [
        'release-msvc-no-symbols-no-lto-v2', str(root), digest(Path(compiler)),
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
        fingerprint = cache_key(root)
        prefix = 'windows-x64-objects-v2-' + os.environ['CACHE_KEY'] + '-' + fingerprint + '-'
        save_key = prefix + os.environ['GITHUB_RUN_ID'] + '-' + os.environ['GITHUB_RUN_ATTEMPT']
        restore_key = existing_cache_key(prefix) or save_key
        print('Selected exact compatible cache key:', restore_key)
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('key=' + fingerprint + '\n')
            output.write('restore_key=' + restore_key + '\n')
            output.write('save_key=' + save_key + '\n')
    elif args.command == 'snapshot':
        print('Recorded source fingerprints:', snapshot(root, args.manifest))
    else:
        unchanged, changed, portable_objects = restore(root, args.manifest, with_mode=True)
        print('Unchanged source timestamps restored:', unchanged)
        print('Changed or new sources kept fresh:', changed)
        if portable_objects:
            flags = '/MP1 /Y-'
            print('Reusing objects; cached machine-specific PCH will not be loaded.')
        else:
            discard_generated_build(root)
            flags = '/MP1'
            print('Header, generator or build inputs changed; using a clean build.')
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('flags=' + flags + '\n')


if __name__ == '__main__':
    main()
