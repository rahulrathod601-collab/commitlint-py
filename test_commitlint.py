import io
import json
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from commitlint_py import lint_message, main


class CommitLintTests(unittest.TestCase):
    def test_valid_messages(self) -> None:
        valid = [
            "feat: add json output",
            "fix(cli): handle empty input",
            "refactor(parser)!: drop legacy regex",
            "docs: update hook setup",
            "ci(github): run tests on 3.12",
        ]
        for msg in valid:
            with self.subTest(msg=msg):
                res = lint_message(msg)
                self.assertTrue(res.ok, res.errors)

    def test_ignores_git_comments_in_commit_file(self) -> None:
        raw = "# Please enter the commit message\n\nfix: trim trailing whitespace\n# Changes to be committed:\n"
        res = lint_message(raw)
        self.assertTrue(res.ok)
        self.assertEqual(res.subject, "fix: trim trailing whitespace")

    def test_rejects_bad_format_and_unknown_type(self) -> None:
        res = lint_message("Added new feature")
        self.assertFalse(res.ok)
        self.assertTrue(any("must match" in e for e in res.errors))

        res2 = lint_message("update: bump version")
        self.assertFalse(res2.ok)
        self.assertTrue(any("unknown type 'update'" in e for e in res2.errors))

    def test_rejects_trailing_period_and_long_subject(self) -> None:
        res = lint_message("fix: handle timeout.")
        self.assertFalse(res.ok)
        self.assertTrue(any("period" in e for e in res.errors))

        long_msg = "feat: " + ("a" * 80)
        res2 = lint_message(long_msg, max_length=72)
        self.assertFalse(res2.ok)
        self.assertTrue(any("max 72" in e for e in res2.errors))

    def test_merge_commit_skipped_by_default_and_checked_in_strict_mode(self) -> None:
        msg = "Merge pull request #12 from user/branch"
        self.assertTrue(lint_message(msg).ok)
        self.assertTrue(lint_message(msg).ignored)
        self.assertFalse(lint_message(msg, allow_ignored=False).ok)

    def test_cli_file_and_json_output(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            msg_file = Path(tmp) / "COMMIT_EDITMSG"
            msg_file.write_text("feat(core): initial commit\n", encoding="utf-8")

            buf = io.StringIO()
            with redirect_stdout(buf):
                code = main(["--file", str(msg_file), "--json"])

            self.assertEqual(code, 0)
            payload = json.loads(buf.getvalue())
            self.assertTrue(payload["ok"])
            self.assertEqual(payload["results"][0]["subject"], "feat(core): initial commit")

    def test_cli_returns_nonzero_on_failure(self) -> None:
        buf = io.StringIO()
        with redirect_stdout(buf):
            code = main(["bad commit message"])
        self.assertEqual(code, 1)
        self.assertIn("[FAIL]", buf.getvalue())


if __name__ == "__main__":
    unittest.main()
