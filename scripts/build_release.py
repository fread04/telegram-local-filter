import argparse
import ctypes
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path


GIB = 1024 ** 3


class MemoryStatus(ctypes.Structure):
    _fields_ = [
        ('length', ctypes.c_uint32), ('load', ctypes.c_uint32),
        ('total_physical', ctypes.c_uint64), ('available_physical', ctypes.c_uint64),
        ('commit_limit', ctypes.c_uint64), ('available_commit', ctypes.c_uint64),
        ('total_virtual', ctypes.c_uint64), ('available_virtual', ctypes.c_uint64),
        ('available_extended', ctypes.c_uint64),
    ]


def memory_status():
    status = MemoryStatus()
    status.length = ctypes.sizeof(status)
    function = ctypes.WinDLL('kernel32', use_last_error=True).GlobalMemoryStatusEx
    function.argtypes = [ctypes.POINTER(MemoryStatus)]
    function.restype = ctypes.c_int
    if not function(ctypes.byref(status)):
        raise ctypes.WinError(ctypes.get_last_error())
    return status


def checkpoint_reason(elapsed, budget, available_commit, disk_free, low_memory_ticks):
    if elapsed >= budget:
        return 'build time checkpoint'
    if available_commit < 2 * GIB:
        return 'virtual memory reserve'
    if min(disk_free) < 2 * GIB:
        return 'disk reserve'
    # The linker can legitimately page with low free RAM while tens of GiB
    # of commit remain. Stop early only when that reserve is also shrinking.
    if low_memory_ticks >= 5 and available_commit < 8 * GIB:
        return 'sustained physical memory pressure'
    return None


def stop_tree(process):
    if process.poll() is None:
        stopped = subprocess.run(
            ['taskkill.exe', '/PID', str(process.pid), '/T', '/F'],
            check=False, timeout=15, creationflags=subprocess.CREATE_NO_WINDOW)
        if stopped.returncode and process.poll() is None:
            raise RuntimeError('Compiler tree could not be stopped safely')
        process.wait(timeout=30)


def build(root, minutes):
    compiler_build = shutil.which('cmake.exe')
    if not compiler_build:
        raise RuntimeError('CMake is required')
    process = subprocess.Popen([
        compiler_build, '--build', str(root / 'out'), '--config', 'Release',
        '--target', 'Telegram', '--parallel', '1', '--',
        '/p:PreferredToolArchitecture=x64', '/p:CL_MPCount=1',
        '/clp:PerformanceSummary',
    ], stdout=sys.stdout, stderr=subprocess.STDOUT,
       creationflags=subprocess.CREATE_NO_WINDOW)
    started = time.monotonic()
    next_report = 0
    low_memory_ticks = 0
    try:
        while process.poll() is None:
            elapsed = time.monotonic() - started
            memory = memory_status()
            free = [shutil.disk_usage(drive).free for drive in ('C:\\', 'D:\\')]
            low_memory_ticks = low_memory_ticks + 1 if memory.available_physical < 256 * 1024 ** 2 else 0
            if elapsed >= next_report:
                print('BUILD_RESOURCES ' + json.dumps({
                    'minutes': round(elapsed / 60, 1),
                    'available_ram_gib': round(memory.available_physical / GIB, 2),
                    'available_commit_gib': round(memory.available_commit / GIB, 2),
                    'commit_limit_gib': round(memory.commit_limit / GIB, 2),
                    'disk_free_gib': [round(value / GIB, 2) for value in free],
                }), flush=True)
                next_report = elapsed + 60
            reason = checkpoint_reason(elapsed, minutes * 60, memory.available_commit, free, low_memory_ticks)
            if reason and process.poll() is None:
                print('BUILD_CHECKPOINT: ' + reason + '; saving partial objects next.', flush=True)
                stop_tree(process)
                return 75
            time.sleep(2)
        return process.returncode
    finally:
        stop_tree(process)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('root', type=Path)
    parser.add_argument('--minutes', type=int, default=150)
    arguments = parser.parse_args()
    if arguments.minutes <= 0:
        parser.error('minutes must be positive')
    root = arguments.root.absolute()
    if not (root / 'out').is_dir():
        parser.error('configured build directory is missing')
    result = build(root, arguments.minutes)
    if os.environ.get('GITHUB_OUTPUT'):
        with open(os.environ['GITHUB_OUTPUT'], 'a', encoding='utf-8') as output:
            output.write('cache_safe=true\n')
    raise SystemExit(result)
