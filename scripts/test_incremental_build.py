import json
import os
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from incremental_build import SCHEMA, restore, snapshot


class IncrementalBuildTest(unittest.TestCase):
    def test_only_identical_tracked_sources_recover_their_old_time(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            for name in ('unchanged.cpp', 'changed.cpp', 'deleted.cpp'):
                (root / name).write_text('old', encoding='utf-8')
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            old = time.time_ns() - 60_000_000_000
            for name in ('unchanged.cpp', 'changed.cpp', 'deleted.cpp'):
                os.utime(root / name, ns=(old, old))
            actual_old = (root / 'unchanged.cpp').stat().st_mtime_ns
            manifest = root / 'snapshot.json'
            snapshot(root, manifest)

            os.utime(root / 'unchanged.cpp', None)
            (root / 'changed.cpp').write_text('new', encoding='utf-8')
            os.utime(root / 'changed.cpp', ns=(old, old))
            (root / 'deleted.cpp').unlink()
            (root / 'added.cpp').write_text('new', encoding='utf-8')
            subprocess.run(['git', 'add', 'added.cpp'], cwd=root, check=True)

            self.assertEqual(restore(root, manifest), (1, 2))
            self.assertEqual((root / 'unchanged.cpp').stat().st_mtime_ns, actual_old)
            self.assertGreater((root / 'changed.cpp').stat().st_mtime_ns, actual_old)
            self.assertGreater((root / 'added.cpp').stat().st_mtime_ns, actual_old)

    def test_snapshot_from_another_location_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            manifest = root / 'snapshot.json'
            manifest.write_text(json.dumps({'schema': SCHEMA, 'root': 'elsewhere', 'files': {}, 'links': {}}))
            with self.assertRaises(ValueError):
                restore(root, manifest)

    def test_cpp_only_edits_allow_portable_objects_but_headers_do_not(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            source = root / 'Telegram' / 'SourceFiles'
            source.mkdir(parents=True)
            (source / 'filter.cpp').write_text('old')
            (source / 'filter.h').write_text('old')
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            manifest = root / 'snapshot.json'
            snapshot(root, manifest)
            self.assertTrue(restore(root, manifest, with_mode=True)[2])
            (source / 'filter.cpp').write_text('new')
            self.assertTrue(restore(root, manifest, with_mode=True)[2])
            (source / 'filter.h').write_text('new')
            self.assertFalse(restore(root, manifest, with_mode=True)[2])
            (source / 'filter.h').unlink()
            self.assertFalse(restore(root, manifest, with_mode=True)[2])

    def test_links_are_fingerprinted_without_reading_their_targets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary).resolve()
            subprocess.run(['git', 'init', '-q', str(root)], check=True)
            (root / 'header.h').write_text('old')
            try:
                (root / 'linked.h').symlink_to('header.h')
                (root / 'outside.h').symlink_to('../missing-outside-target.h')
            except OSError as error:
                self.skipTest(str(error))
            subprocess.run(['git', 'add', '.'], cwd=root, check=True)
            manifest = root / 'snapshot.json'
            snapshot(root, manifest)
            saved = json.loads(manifest.read_text())
            self.assertEqual(saved['links']['outside.h'], '../missing-outside-target.h')
            self.assertNotIn('outside.h', saved['files'])
            self.assertTrue(restore(root, manifest, with_mode=True)[2])
            (root / 'linked.h').unlink()
            (root / 'linked.h').symlink_to('outside.h')
            self.assertFalse(restore(root, manifest, with_mode=True)[2])


if __name__ == '__main__':
    unittest.main()
