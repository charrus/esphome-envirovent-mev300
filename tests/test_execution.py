"""Compile and execute actual YAML C++ and control actions on the host."""
import unittest
from pathlib import Path
import subprocess
import sys

class ExecutionTests(unittest.TestCase):
    def test_control_startup_guards_and_receiver(self):
        harness = Path(__file__).with_name('run_host_checks.py')
        self.assertTrue(harness.exists(), 'host execution harness must exist')
        subprocess.run([sys.executable, str(harness)], check=True)

if __name__ == '__main__':
    unittest.main()
