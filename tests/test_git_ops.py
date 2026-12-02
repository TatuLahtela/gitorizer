import logging
import subprocess
import tempfile
import unittest
from pathlib import Path

from gitorizer import git_ops


def git(cwd: Path, *args: str) -> str:
    return subprocess.run(
        ["git", *args], cwd=cwd, check=True, capture_output=True, text=True
    ).stdout.strip()


def commit_file(repo: Path, name: str, content: str) -> None:
    (repo / name).write_text(content)
    git(repo, "add", name)
    git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-m", name)


class FastForwardTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        root = Path(self._tmp.name)
        self.upstream = root / "upstream"
        self.upstream.mkdir()
        git(self.upstream, "init", "-b", "main")
        commit_file(self.upstream, "a.txt", "1")
        self.local = root / "local"
        git(root, "clone", str(self.upstream), str(self.local))

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_fast_forwards_tracking_branch_and_keeps_uncommitted_work(self) -> None:
        commit_file(self.upstream, "b.txt", "2")
        (self.local / "wip.txt").write_text("draft")

        self.assertTrue(git_ops.fast_forward(self.local))

        self.assertEqual(git(self.local, "rev-parse", "HEAD"), git(self.upstream, "rev-parse", "HEAD"))
        self.assertEqual((self.local / "wip.txt").read_text(), "draft")
        self.assertIn("?? wip.txt", git(self.local, "status", "--porcelain"))

    def test_branch_without_upstream_is_skipped(self) -> None:
        git(self.local, "switch", "-c", "feature")
        before = git(self.local, "rev-parse", "HEAD")

        self.assertFalse(git_ops.fast_forward(self.local))

        self.assertEqual(git(self.local, "rev-parse", "HEAD"), before)

    def test_diverged_branch_is_left_untouched(self) -> None:
        commit_file(self.upstream, "b.txt", "2")
        commit_file(self.local, "c.txt", "3")
        before = git(self.local, "rev-parse", "HEAD")

        self.assertFalse(git_ops.fast_forward(self.local))

        self.assertEqual(git(self.local, "rev-parse", "HEAD"), before)

    def test_quiet_diverged_branch_logs_no_warning(self) -> None:
        commit_file(self.upstream, "b.txt", "2")
        commit_file(self.local, "c.txt", "3")

        with self.assertNoLogs("gitorizer.git_ops", level=logging.WARNING):
            self.assertFalse(git_ops.fast_forward(self.local, quiet=True))


if __name__ == "__main__":
    unittest.main()
