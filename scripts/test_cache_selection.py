import unittest

from incremental_build import select_existing_cache


class CacheSelectionTest(unittest.TestCase):
    def test_literal_backslash_prefix_selects_newest_complete_key(self):
        prefix = 'objects-\\798-sdk-compiler-'
        entries = [
            {'ref': 'refs/heads/main', 'key': prefix + '1-1', 'created_at': '2026-12-01'},
            {'ref': 'refs/heads/main', 'key': prefix + '2-1', 'created_at': '2026-12-02'},
        ]
        self.assertEqual(select_existing_cache(entries, prefix, 'refs/heads/main'), prefix + '2-1')

    def test_other_branch_and_incompatible_compiler_are_ignored(self):
        entries = [
            {'ref': 'refs/pull/3/merge', 'key': 'objects-compatible-1', 'created_at': '2026-12-03'},
            {'ref': 'refs/heads/main', 'key': 'objects-other-2', 'created_at': '2026-12-04'},
        ]
        self.assertIsNone(select_existing_cache(entries, 'objects-compatible-', 'refs/heads/main'))

    def test_newline_key_cannot_inject_a_workflow_output(self):
        entry = {'ref': 'refs/heads/main', 'key': 'objects-1\nother=value', 'created_at': '2026-12-02'}
        self.assertIsNone(select_existing_cache([entry], 'objects-', 'refs/heads/main'))
