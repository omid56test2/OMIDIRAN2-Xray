"""Tests for validating the Telegram Web Proxy container supervisor PID."""
from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import main


class WebProxySupervisorPidTests(unittest.TestCase):
    def _write_cmdline(self, root: Path, pid: int, value: bytes) -> None:
        process_dir = root / str(pid)
        process_dir.mkdir(parents=True, exist_ok=True)
        (process_dir / "cmdline").write_bytes(value)

    def test_docker_pid_one_is_accepted_when_it_is_the_container_entrypoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc_root = Path(temporary)
            self._write_cmdline(
                proc_root, 1, b"/bin/bash\\0/usr/local/bin/run-container.sh\\0"
            )
            self.assertEqual(
                main._verified_webproxy_supervisor_pid("1", proc_root=proc_root),
                1,
            )

    def test_pid_one_is_rejected_when_it_is_not_our_entrypoint(self):
        with tempfile.TemporaryDirectory() as temporary:
            proc_root = Path(temporary)
            self._write_cmdline(proc_root, 1, b"/sbin/init\\0")
            with self.assertRaisesRegex(RuntimeError, "does not match"):
                main._verified_webproxy_supervisor_pid(1, proc_root=proc_root)

    def test_missing_process_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(RuntimeError, "process is not available"):
                main._verified_webproxy_supervisor_pid(1234, proc_root=Path(temporary))

    def test_non_positive_pid_is_rejected(self):
        with tempfile.TemporaryDirectory() as temporary:
            with self.assertRaisesRegex(RuntimeError, "PID is invalid"):
                main._verified_webproxy_supervisor_pid(0, proc_root=Path(temporary))


if __name__ == "__main__":
    unittest.main()
