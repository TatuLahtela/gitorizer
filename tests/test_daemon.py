import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from gitorizer.config import RepoConfig
from gitorizer.daemon import _sync_once, _pull_loop


def repo_config() -> RepoConfig:
    return RepoConfig(
        path=Path("/notes"),
        push=False,
        pull_interval=60,
        commit_debounce=1,
        auto_commit=True,
    )


def pull_only_config() -> RepoConfig:
    return RepoConfig(
        path=Path("/code"),
        push=False,
        pull_interval=300,
        commit_debounce=1,
        auto_commit=False,
    )


class PullOnceTest(unittest.TestCase):
    @patch("gitorizer.daemon.git_ops")
    def test_pull_that_moves_head_reports_content_change(self, git_ops: Mock) -> None:
        content_change = Mock()
        git_ops.head.side_effect = ["abc", "def"]
        git_ops.pull.return_value = True

        _sync_once(repo_config(), content_change)

        content_change.assert_called_once_with()

    @patch("gitorizer.daemon.git_ops")
    def test_pull_without_new_commits_reports_nothing(self, git_ops: Mock) -> None:
        content_change = Mock()
        git_ops.head.return_value = "abc"
        git_ops.pull.return_value = True

        _sync_once(repo_config(), content_change)

        content_change.assert_not_called()

    @patch("gitorizer.daemon.git_ops")
    def test_failed_pull_reports_nothing(self, git_ops: Mock) -> None:
        content_change = Mock()
        git_ops.head.return_value = "abc"
        git_ops.pull.return_value = False

        _sync_once(repo_config(), content_change)

        content_change.assert_not_called()


class SyncOnceTest(unittest.TestCase):
    @patch("gitorizer.daemon.git_ops")
    def test_auto_commit_repo_pulls_with_rebase(self, git_ops: Mock) -> None:
        git_ops.head.return_value = "abc"
        git_ops.pull.return_value = True

        _sync_once(repo_config())

        git_ops.pull.assert_called_once_with(Path("/notes"))
        git_ops.fast_forward.assert_not_called()

    @patch("gitorizer.daemon.git_ops")
    def test_pull_only_repo_fast_forwards_and_never_rebases(self, git_ops: Mock) -> None:
        content_change = Mock()
        git_ops.head.side_effect = ["abc", "def"]
        git_ops.fast_forward.return_value = True

        _sync_once(pull_only_config(), content_change)

        git_ops.fast_forward.assert_called_once_with(Path("/code"), quiet=False)
        git_ops.pull.assert_not_called()
        content_change.assert_called_once_with()


class PullLoopTest(unittest.TestCase):
    @patch("gitorizer.daemon.git_ops")
    def test_repeated_fast_forward_failures_warn_only_once(self, git_ops: Mock) -> None:
        stop = Mock()
        stop.wait.side_effect = [False, False, False, False, True]
        git_ops.head.return_value = "abc"
        git_ops.fast_forward.side_effect = [False, False, True, False]

        _pull_loop(pull_only_config(), stop)

        quiet_flags = [c.kwargs["quiet"] for c in git_ops.fast_forward.call_args_list]
        self.assertEqual(quiet_flags, [False, True, True, False])


if __name__ == "__main__":
    unittest.main()
