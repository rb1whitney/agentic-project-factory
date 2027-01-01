"""Check out one commit of a repository into a temporary folder, so reports describe commits and never loose edits."""

import contextlib
import subprocess
import tempfile
from pathlib import Path


def git(repo, *args):
    done = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True)
    if done.returncode:
        raise SystemExit(f"stopped: git {args[0]} failed in {repo}: {done.stderr.strip()[:200]}")
    return done.stdout.strip()


def take(repo, ref, dest):
    """A full clone at one commit. It borrows the original's history, so it is quick and changes nothing there."""
    sha = git(repo, "rev-parse", "--verify", "--end-of-options", f"{ref}^{{commit}}")
    dest.parent.mkdir(parents=True, exist_ok=True)
    git(repo, "clone", "--quiet", "--shared", "--no-checkout", ".", str(dest.resolve()))
    git(dest, "checkout", "--quiet", "--detach", sha)
    if "origin" in git(repo, "remote").split():
        git(dest, "remote", "set-url", "origin", git(repo, "remote", "get-url", "origin"))
    else:
        git(dest, "remote", "remove", "origin")
    return sha


@contextlib.contextmanager
def many(root, refs):
    """Yield (folder, {repo: commit}) holding every repo in {path relative to root: ref} at that same relative path."""
    with tempfile.TemporaryDirectory(prefix="orgwiki-") as tmp:
        for repo in refs:
            if Path(repo).is_absolute() or ".." in Path(repo).parts:
                raise SystemExit(f"stopped: {repo} must be a path below the folder you run this in")
        yield Path(tmp), {repo: take(Path(root) / repo, ref, Path(tmp) / repo) for repo, ref in refs.items()}
