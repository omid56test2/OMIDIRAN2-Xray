"""Syntax checks for the inline JavaScript shipped in the dashboard HTML."""
from __future__ import annotations

import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from pages import DASHBOARD_HTML


class DashboardJavaScriptTests(unittest.TestCase):
    def test_inline_scripts_parse_with_node(self):
        node = shutil.which("node")
        self.assertIsNotNone(node, "Node.js is required for dashboard JavaScript checks.")

        scripts = []
        pattern = re.compile(r"<script\\b([^>]*)>(.*?)</script\\s*>", re.IGNORECASE | re.DOTALL)
        for match in pattern.finditer(DASHBOARD_HTML):
            attrs, body = match.group(1), match.group(2)
            if re.search(r"\\bsrc\\s*=", attrs, re.IGNORECASE):
                continue
            type_match = re.search(r"""\\btype\\s*=\\s*["']([^"']+)["']""", attrs, re.IGNORECASE)
            if type_match and type_match.group(1).lower() not in {
                "text/javascript", "application/javascript", "module"
            }:
                continue
            if body.strip():
                scripts.append(body)

        self.assertTrue(scripts, "No inline JavaScript blocks were found in DASHBOARD_HTML.")

        for index, script in enumerate(scripts, start=1):
            with self.subTest(script_block=index):
                with tempfile.NamedTemporaryFile(
                    mode="w", encoding="utf-8", suffix=".js", delete=False
                ) as handle:
                    handle.write(script)
                    js_path = Path(handle.name)
                try:
                    result = subprocess.run(
                        [node, "--check", str(js_path)],
                        capture_output=True,
                        text=True,
                        check=False,
                    )
                    self.assertEqual(
                        result.returncode,
                        0,
                        f"Inline script block {index} failed Node syntax check:\\n"
                        f"{result.stdout}\\n{result.stderr}",
                    )
                finally:
                    js_path.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
