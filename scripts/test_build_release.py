import sys
import unittest

from build_release import GIB, checkpoint_reason, memory_status


class ResourceGuardTest(unittest.TestCase):
    def test_normal_build_continues(self):
        self.assertIsNone(checkpoint_reason(60, 9000, 10 * GIB, [10 * GIB, 10 * GIB], 0))

    def test_time_memory_and_disk_pressure_checkpoint(self):
        cases = [
            (9000, 9000, 10 * GIB, [10 * GIB], 0),
            (60, 9000, GIB, [10 * GIB], 0),
            (60, 9000, 10 * GIB, [10 * GIB, GIB], 0),
            (60, 9000, 10 * GIB, [10 * GIB], 5),
        ]
        for case in cases:
            with self.subTest(case=case):
                self.assertIsNotNone(checkpoint_reason(*case))

    @unittest.skipUnless(sys.platform == 'win32', 'Windows memory API')
    def test_windows_memory_probe(self):
        memory = memory_status()
        self.assertGreater(memory.total_physical, 0)
        self.assertGreater(memory.available_commit, 0)
        self.assertLessEqual(memory.available_commit, memory.commit_limit)


if __name__ == '__main__':
    unittest.main()
