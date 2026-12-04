import os
import subprocess
from pathlib import Path
from typing import Any

from app.config.filesystem_config import PROJECT_ROOT


class GitServiceError(RuntimeError):
    """Raised when a read-only Git inspection fails."""


class GitService:
    """Expose bounded, read-only Git status and diff operations."""

    def __init__(self, repository_root: Path = PROJECT_ROOT, timeout_seconds: int = 8) -> None:
        self.repository_root = repository_root.resolve()
        self.timeout_seconds = timeout_seconds

    def _run(self, *args: str) -> str:
        if not (self.repository_root / ".git").exists():
            raise GitServiceError("The project directory is not a Git repository.")
        environment = os.environ.copy()
        environment["GIT_OPTIONAL_LOCKS"] = "0"
        try:
            result = subprocess.run(
                ["git", "-C", str(self.repository_root), "-c", "core.fsmonitor=false", *args],
                capture_output=True, text=True, encoding="utf-8", errors="replace",
                timeout=self.timeout_seconds, check=False, shell=False,
                stdin=subprocess.DEVNULL, env=environment,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise GitServiceError(f"Git inspection failed: {exc}") from exc
        if result.returncode != 0:
            raise GitServiceError(result.stderr.strip() or "Git returned an error.")
        return result.stdout

    def status(self) -> dict[str, Any]:
        branch = self._run("branch", "--show-current").strip()
        porcelain = self._run("status", "--porcelain=v1", "--", "workspace")
        entries = []
        for line in porcelain.splitlines():
            if len(line) < 4:
                continue
            entries.append({
                "index_status": line[0], "worktree_status": line[1], "path": line[3:]
            })
        return {"branch": branch, "workspace_changes": entries, "count": len(entries)}

    def diff(self, relative_path: str | None = None) -> dict[str, Any]:
        pathspec = "workspace"
        if relative_path:
            normalized = relative_path.replace("\\", "/")
            parts = normalized.split("/")
            if normalized.startswith("/") or any(part in {"", ".", ".."} for part in parts):
                raise GitServiceError("Invalid workspace-relative path.")
            pathspec = f"workspace/{normalized}"
        output = self._run(
            "diff", "HEAD", "--no-ext-diff", "--no-textconv", "--no-renames", "--", pathspec
        )
        truncated = len(output) > 200_000
        if truncated:
            output = output[:200_000] + "\n[diff truncated at 200 KB]"
        return {"diff": output, "truncated": truncated}
