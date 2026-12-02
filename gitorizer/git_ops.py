import logging
import subprocess
from datetime import datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def _run(args: list[str], cwd: Path) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=cwd, capture_output=True, text=True)


def _log_git_failure(result: subprocess.CompletedProcess, repo_path: Path) -> None:
    """Log detailed information about a failed git command."""
    cmd_str = " ".join(result.args)
    details = [f"command='{cmd_str}'", f"returncode={result.returncode}"]
    if result.stderr.strip():
        details.append(f"stderr='{result.stderr.strip()}'")
    if result.stdout.strip():
        details.append(f"stdout='{result.stdout.strip()}'")
    logger.error("Git command failed in %s: %s", repo_path, ", ".join(details))


def get_changed_files(repo_path: Path) -> list[str]:
    """Stage all changes and return list of changed filenames. Empty list means nothing to commit."""
    add_result = _run(["git", "add", "-A"], cwd=repo_path)
    if add_result.returncode != 0:
        _log_git_failure(add_result, repo_path)
        return []

    status_result = _run(["git", "status", "--porcelain"], cwd=repo_path)
    if status_result.returncode != 0:
        _log_git_failure(status_result, repo_path)
        return []

    changed: list[str] = []
    for line in status_result.stdout.splitlines():
        if line.strip():
            # porcelain format: "XY filename" — filename starts at column 3
            changed.append(line[3:].strip())
    return changed


def commit(repo_path: Path, changed_files: list[str]) -> bool:
    """Commit staged changes with an auto-generated message. Returns True on success."""
    timestamp = datetime.now().strftime("%Y-%m-%dT%H:%M")
    files_str = ", ".join(changed_files[:10])
    if len(changed_files) > 10:
        files_str += f", ... (+{len(changed_files) - 10} more)"
    message = f"gitorizer: auto-commit {timestamp} [{files_str}]"

    result = _run(["git", "commit", "-m", message], cwd=repo_path)
    if result.returncode != 0:
        _log_git_failure(result, repo_path)
        return False

    logger.info("Committed in %s: %s", repo_path, message)
    return True


def push(repo_path: Path) -> bool:
    """Push to the configured remote. Returns True on success."""
    result = _run(["git", "push"], cwd=repo_path)
    if result.returncode != 0:
        _log_git_failure(result, repo_path)
        return False
    logger.info("Pushed %s", repo_path)
    return True


def pull(repo_path: Path) -> bool:
    """Pull with rebase. Logs errors but does not raise. Returns True on success."""
    result = _run(["git", "pull", "--rebase"], cwd=repo_path)
    if result.returncode != 0:
        _log_git_failure(result, repo_path)
        return False
    logger.info("Pulled %s", repo_path)
    return True


def fast_forward(repo_path: Path, quiet: bool = False) -> bool:
    """
    Fetch, then fast-forward the checked-out branch to its upstream.
    Never rebases, merges or commits, so local work is left as it is.
    Returns True when the branch is now up to date with its upstream.
    quiet=True logs a blocked fast-forward at debug level instead of warning.
    """
    if not fetch(repo_path):
        return False

    upstream = _run(["git", "rev-parse", "--abbrev-ref", "@{upstream}"], cwd=repo_path)
    if upstream.returncode != 0:
        logger.debug("No upstream for the checked-out branch in %s; skipping", repo_path)
        return False

    result = _run(["git", "merge", "--ff-only", "@{upstream}"], cwd=repo_path)
    if result.returncode != 0:
        logger.log(
            logging.DEBUG if quiet else logging.WARNING,
            "Cannot fast-forward %s to %s (diverged or local changes in the way)",
            repo_path,
            upstream.stdout.strip(),
        )
        return False
    logger.info("Fast-forwarded %s", repo_path)
    return True


def head(repo_path: Path) -> str | None:
    """Return the current HEAD object id, or None if it cannot be read."""
    result = _run(["git", "rev-parse", "HEAD"], cwd=repo_path)
    if result.returncode != 0:
        _log_git_failure(result, repo_path)
        return None
    return result.stdout.strip()


def fetch(repo_path: Path) -> bool:
    """Fetch from remote. Returns True on success."""
    result = _run(["git", "fetch"], cwd=repo_path)
    if result.returncode != 0:
        _log_git_failure(result, repo_path)
        return False
    return True
