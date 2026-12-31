"""Chạy: python -m unittest -v test_codex_server  (không gọi Codex, không tốn quota)."""
import json
import unittest

import codex_server as s


def events(*items):
    return "\n".join(json.dumps(i) for i in items)


class BuildCommandTests(unittest.TestCase):
    def test_new_session_reads_prompt_from_stdin(self):
        cmd = s.build_command("read-only", "C:/x", skip_git_check=True)
        self.assertEqual(cmd[1:5], ["exec", "--sandbox", "read-only", "-C"])
        self.assertEqual(cmd[-2:], ["--json", "-"])
        self.assertIn("--skip-git-repo-check", cmd)

    def test_resume_keeps_sandbox_before_subcommand(self):
        sid = "01a24041-e7f8-7550-97bc-8d44ba027653"
        cmd = s.build_command("workspace-write", "C:/x", "m1", "high", sid)
        self.assertLess(cmd.index("--sandbox"), cmd.index("resume"))
        self.assertEqual(cmd[-4:], ["resume", "--json", sid, "-"])
        self.assertIn('model_reasoning_effort="high"', cmd)

    def test_windows_sandbox_override_is_opt_in(self):
        original = s.WINDOWS_SANDBOX
        try:
            s.WINDOWS_SANDBOX = ""
            self.assertFalse(any("windows.sandbox" in a for a in s.build_command("read-only", ".")))
            s.WINDOWS_SANDBOX = "unelevated"
            self.assertIn('windows.sandbox="unelevated"', s.build_command("read-only", "."))
            s.WINDOWS_SANDBOX = "none"
            with self.assertRaises(ValueError):
                s.build_command("read-only", ".")
        finally:
            s.WINDOWS_SANDBOX = original

    def test_rejects_bad_effort_and_session(self):
        with self.assertRaises(ValueError):
            s.build_command("read-only", ".", effort="huge")
        with self.assertRaises(ValueError):
            s.build_command("read-only", ".", session_id="--dangerously-bypass-approvals-and-sandbox")


class ParseTests(unittest.TestCase):
    def test_collects_session_text_and_warnings(self):
        out = events(
            {"type": "thread.started", "thread_id": "abc"},
            {"type": "item.completed", "item": {"type": "error", "message": "warn"}},
            {"type": "item.completed", "item": {"type": "agent_message", "text": "OK"}},
        ) + "\nnot json"
        self.assertEqual(s.parse_events(out), ("abc", "OK", ["warn"], ""))

    def test_failed_turn_is_reported(self):
        out = events({"type": "thread.started", "thread_id": "abc"},
                     {"type": "turn.failed", "error": {"message": "quota"}})
        result = s.format_result(out, "", 1)
        self.assertTrue(result.startswith("session_id: abc"))
        self.assertIn("quota", result)

    def test_long_output_is_cut_but_keeps_session_id(self):
        out = events({"type": "thread.started", "thread_id": "abc"},
                     {"type": "item.completed", "item": {"type": "agent_message", "text": "x" * 50000}})
        result = s.format_result(out, "", 0)
        self.assertTrue(result.startswith("session_id: abc"))
        self.assertLess(len(result), s.MAX_OUT + 100)


if __name__ == "__main__":
    unittest.main()
