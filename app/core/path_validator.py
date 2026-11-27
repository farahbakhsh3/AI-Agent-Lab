
import os
import stat
from pathlib import Path, PureWindowsPath

from app.config.filesystem_config import ALLOW_HIDDEN_FILES


class PathValidationError(ValueError):
    """Raised when a requested path violates filesystem security rules."""


class PathValidator:
    """
    Validate paths and restrict access to a configured workspace.

    User-supplied paths must always be relative to the workspace.
    Existing symbolic links and Windows reparse points are rejected.
    """

    _WINDOWS_RESERVED_NAMES = {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{i}" for i in range(1, 10)),
        *(f"LPT{i}" for i in range(1, 10)),
    }

    _INVALID_WINDOWS_CHARS = set('<>:"|?*')

    def __init__(self, workspace_root: Path) -> None:
        self.workspace_root = Path(workspace_root).absolute()

        if not self.workspace_root.exists():
            raise PathValidationError("Workspace directory does not exist.")

        if not self.workspace_root.is_dir():
            raise PathValidationError("Workspace root must be a directory.")

        self._reject_reparse_point(self.workspace_root)

        self.workspace_root = self.workspace_root.resolve(strict=True)

    @staticmethod
    def _reject_reparse_point(path: Path) -> None:
        """
        Reject symbolic links and Windows reparse points.

        Windows junctions and other reparse points are included.
        """
        try:
            file_stat = path.lstat()
        except OSError as exc:
            raise PathValidationError(
                f"Cannot inspect path: {path}"
            ) from exc

        if stat.S_ISLNK(file_stat.st_mode):
            raise PathValidationError(
                f"Symbolic links are not allowed: {path}"
            )

        reparse_attribute = getattr(
            stat,
            "FILE_ATTRIBUTE_REPARSE_POINT",
            0x400,
        )

        file_attributes = getattr(file_stat, "st_file_attributes", 0)

        if file_attributes & reparse_attribute:
            raise PathValidationError(
                f"Reparse points are not allowed: {path}"
            )

    @staticmethod
    def is_hidden(path: Path) -> bool:
        """Return whether a path is hidden by name or Windows attributes."""
        if path.name.startswith("."):
            return True

        try:
            file_attributes = getattr(path.lstat(), "st_file_attributes", 0)
        except OSError:
            return False

        hidden_attribute = getattr(stat, "FILE_ATTRIBUTE_HIDDEN", 0x2)
        return bool(file_attributes & hidden_attribute)

    @classmethod
    def _validate_component(cls, component: str) -> None:
        if not component or component in {".", ".."}:
            raise PathValidationError("Invalid path component.")

        if component.endswith((" ", ".")):
            raise PathValidationError(
                "Path components cannot end with spaces or dots."
            )

        if any(ord(char) < 32 for char in component):
            raise PathValidationError(
                "Control characters are not allowed in paths."
            )

        if any(char in cls._INVALID_WINDOWS_CHARS for char in component):
            raise PathValidationError(
                f"Invalid character in path component: {component}"
            )

        # Windows reserves device names even when followed by an extension.
        device_name = component.split(".", maxsplit=1)[0].upper()

        if device_name in cls._WINDOWS_RESERVED_NAMES:
            raise PathValidationError(
                f"Reserved Windows device name: {component}"
            )

    def resolve_path(
        self,
        relative_path: str,
        *,
        allow_root: bool = False,
        must_exist: bool = False,
    ) -> Path:
        """
        Resolve a user-supplied relative path inside the workspace.

        Args:
            relative_path: Path relative to the workspace.
            allow_root: Whether an empty path may refer to the workspace.
            must_exist: Whether the target must already exist.

        Returns:
            An absolute, validated Path.

        Raises:
            PathValidationError: If the path is invalid or outside workspace.
        """
        if not isinstance(relative_path, str):
            raise PathValidationError("Path must be a string.")

        if "\x00" in relative_path:
            raise PathValidationError("Null bytes are not allowed.")

        if not relative_path:
            if allow_root:
                return self.workspace_root

            raise PathValidationError("Empty paths are not allowed.")

        # Reject Windows absolute paths, drive paths and UNC paths.
        windows_path = PureWindowsPath(relative_path)

        if windows_path.is_absolute() or windows_path.drive or windows_path.root:
            raise PathValidationError(
                "Absolute paths are not allowed."
            )

        # Accept either separator, but interpret all paths relative to root.
        normalized = relative_path.replace("\\", "/")

        if normalized.startswith("/"):
            raise PathValidationError("Absolute paths are not allowed.")

        components = normalized.split("/")

        for component in components:
            self._validate_component(component)

            if not ALLOW_HIDDEN_FILES and component.startswith("."):
                raise PathValidationError(
                    "Hidden files and directories are not accessible."
                )

        candidate = self.workspace_root.joinpath(*components)

        try:
            resolved = candidate.resolve(strict=False)
            common_path = os.path.commonpath(
                [
                    str(self.workspace_root),
                    str(resolved),
                ]
            )
        except (OSError, ValueError, RuntimeError) as exc:
            raise PathValidationError(
                "Unable to resolve the requested path."
            ) from exc

        if os.path.normcase(common_path) != os.path.normcase(
            str(self.workspace_root)
        ):
            raise PathValidationError(
                "Access outside the workspace is forbidden."
            )

        # Inspect every existing component to reject symlinks,
        # junctions and non-directory intermediate components.
        current = self.workspace_root

        for index, component in enumerate(components):
            current = current / component

            if current.exists() or current.is_symlink():
                if not ALLOW_HIDDEN_FILES and self.is_hidden(current):
                    raise PathValidationError(
                        "Hidden files and directories are not accessible."
                    )

                self._reject_reparse_point(current)

                is_last = index == len(components) - 1

                if not is_last and not current.is_dir():
                    raise PathValidationError(
                        "An intermediate path component is not a directory."
                    )

        if must_exist and not candidate.exists():
            raise PathValidationError("Requested path does not exist.")

        return resolved
