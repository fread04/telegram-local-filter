import sys
import subprocess
import unittest

from build_release import GIB, checkpoint_reason, memory_status, stop_tree


class ResourceGuardTest(unittest.TestCase):
    def test_normal_build_continues(self):
        self.assertIsNone(checkpoint_reason(60, 9000, 10 * GIB, [10 * GIB, 10 * GIB], 0))

    def test_time_memory_and_disk_pressure_checkpoint(self):
        cases = [
            (9000, 9000, 10 * GIB, [10 * GIB], 0),
            (60, 9000, GIB, [10 * GIB], 0),
            (60, 9000, 10 * GIB, [10 * GIB, GIB], 0),
            (60, 9000, 6 * GIB, [10 * GIB], 5),
        ]
        for case in cases:
            with self.subTest(case=case):
                self.assertIsNotNone(checkpoint_reason(*case))

    def test_linker_can_page_with_a_large_commit_reserve(self):
        self.assertIsNone(checkpoint_reason(580, 18000, 50 * GIB, [26 * GIB, 101 * GIB], 5))

    @unittest.skipUnless(sys.platform == 'win32', 'Windows memory API')
    def test_windows_memory_probe(self):
        memory = memory_status()
        self.assertGreater(memory.total_physical, 0)
        self.assertGreater(memory.available_commit, 0)
        self.assertLessEqual(memory.available_commit, memory.commit_limit)

    @unittest.skipUnless(sys.platform == 'win32', 'Windows process tree')
    def test_checkpoint_stops_its_own_process(self):
        process = subprocess.Popen(
            [sys.executable, '-c', 'import time; time.sleep(30)'],
            creationflags=subprocess.CREATE_NO_WINDOW)
        try:
            stop_tree(process)
            self.assertIsNotNone(process.poll())
        finally:
            if process.poll() is None:
                process.kill()
                process.wait()


if __name__ == '__main__':
    unittest.main()
