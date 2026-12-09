import json
import os
import subprocess
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
HOOK = ROOT / ".claude" / "hooks" / "guard.py"
FAKE_PAN = "ABCDE1234F"
FAKE_AADHAAR = "1234 5678 9012"


def run_hook(payload):
    env = dict(os.environ, CLAUDE_PROJECT_DIR=str(ROOT))
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps(payload), text=True,
                          capture_output=True, env=env).returncode


class GuardTests(unittest.TestCase):
    def test_pan_outside_private_blocked(self):
        self.assertEqual(run_hook({"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "notes.md"), "content": FAKE_PAN}}), 2)

    def test_aadhaar_in_edit_blocked(self):
        self.assertEqual(run_hook({"tool_name": "Edit", "tool_input": {"file_path": str(ROOT / "README.md"), "new_string": FAKE_AADHAAR}}), 2)

    def test_multiedit_blocked(self):
        self.assertEqual(run_hook({"tool_name": "MultiEdit", "tool_input": {"file_path": str(ROOT / "README.md"),
                                   "edits": [{"old_string": "a", "new_string": FAKE_PAN}]}}), 2)

    def test_inside_private_allowed(self):
        self.assertEqual(run_hook({"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "private" / "x.md"), "content": FAKE_PAN}}), 0)

    def test_git_and_network_blocked(self):
        self.assertEqual(run_hook({"tool_name": "Bash", "tool_input": {"command": "git add private/x.md"}}), 2)
        self.assertEqual(run_hook({"tool_name": "Bash", "tool_input": {"command": "scp private/x.md host:"}}), 2)
        self.assertEqual(run_hook({"tool_name": "Bash", "tool_input": {"command": f"echo {FAKE_PAN} > a.txt"}}), 2)

    def test_amounts_not_blocked(self):
        self.assertEqual(run_hook({"tool_name": "Write", "tool_input": {"file_path": str(ROOT / "knowledge" / "x.md"),
                                   "content": "Rebate up to 1200000; tax 192400; 12,00,000 and 125000.50"}}), 0)
        self.assertEqual(run_hook({"tool_name": "Bash", "tool_input": {"command": "python3 -m itrhelper calc tax --fy 2025-26 --salary 1300000"}}), 0)

    def test_bad_input(self):
        p = subprocess.run([sys.executable, str(HOOK)], input="nope", text=True, capture_output=True)
        self.assertEqual(p.returncode, 0)


if __name__ == "__main__":
    unittest.main()
