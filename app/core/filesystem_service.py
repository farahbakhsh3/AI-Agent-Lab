
import hashlib
import heapq
import os
import stat
import tempfile
from pathlib import Path
from typing import Any

from app.config.filesystem_config import (
    MAX_READ_SIZE,
    MAX_WRITE_SIZE,
    ALLOW_HIDDEN_FILES,
    MAX_TREE_DEPTH,
    MAX_TREE_ENTRIES,
)
from app.core.filesystem_permissions import (
    PermissionManager,
    FilesystemPermission,
)
from app.core.path_validator import (
    PathValidator,
    PathValidationError,
)


class FileSystemError(Exception):
    """Base exception for filesystem operations."""


class FileSystemService:
    """
    Provide controlled access to workspace files.

    All paths are validated through PathValidator.
    """

    def __init__(
        self,
        validator: PathValidator,
        permission_manager: PermissionManager,
        max_read_size: int = MAX_READ_SIZE,
        max_write_size: int = MAX_WRITE_SIZE,
    ) -> None:
        self.validator = validator
        self.permission_manager = permission_manager
        self.max_read_size = max_read_size
        self.max_write_size = max_write_size

    def _require_permission(
        self,
        agent_name: str,
        permission: str,
    ) -> None:
        """Require an explicit permission before accessing the workspace."""
        self.permission_manager.require(agent_name, permission)

    @staticmethod
    def _is_hidden(path: Path) -> bool:
        return PathValidator.is_hidden(path)

    @staticmethod
    def _calculate_hash(content: bytes) -> str:
        return hashlib.sha256(content).hexdigest()


    def _resolve_parent(self, path: Path) -> Path:
        """Validate the parent directory of a workspace item."""
        parent = path.parent

        if parent == self.validator.workspace_root:
            return self.validator.workspace_root

        relative_parent = parent.relative_to(
            self.validator.workspace_root
        ).as_posix()

        return self.validator.resolve_path(
            relative_parent,
            must_exist=True,
        )

    def list_directory(
        self,
        relative_path: str = "",
        *,
        agent_name: str,
    ) -> list[dict[str, Any]]:
        """List files and directories inside a workspace directory."""
        self._require_permission(agent_name, FilesystemPermission.READ)
        try:
            directory = self.validator.resolve_path(
                relative_path,
                allow_root=True,
                must_exist=True,
            )

            if not directory.is_dir():
                raise FileSystemError(
                    "Requested path is not a directory."
                )

            results: list[dict[str, Any]] = []

            for item in directory.iterdir():

                if not ALLOW_HIDDEN_FILES and self._is_hidden(item):
                    continue

                item_relative_path = item.relative_to(
                    self.validator.workspace_root
                ).as_posix()

                try:
                    validated_item = self.validator.resolve_path(
                        item_relative_path,
                        must_exist=True,
                    )
                except PathValidationError:
                    continue

                item_stat = validated_item.stat()

                if stat.S_ISDIR(item_stat.st_mode):
                    item_type = "directory"
                elif stat.S_ISREG(item_stat.st_mode):
                    item_type = "file"
                else:
                    continue

                results.append({
                    "name": item.name,
                    "path": item_relative_path,
                    "type": item_type,
                    "size": (
                        item_stat.st_size
                        if item_type == "file"
                        else None
                    ),
                })

            return sorted(
                results,
                key=lambda item: (
                    item["type"] != "directory",
                    item["name"].lower(),
                ),
            )

        except (OSError, PathValidationError) as exc:
            raise FileSystemError(
                f"Unable to list directory: {exc}"
            ) from exc

    def read_file(
        self,
        relative_path: str,
        *,
        agent_name: str,
    ) -> str:
        """Read a UTF-8 text file inside the workspace."""
        self._require_permission(agent_name, FilesystemPermission.READ)

        try:
            file_path = self.validator.resolve_path(
                relative_path,
                must_exist=True,
            )

            file_stat = file_path.stat()

            if not stat.S_ISREG(file_stat.st_mode):
                raise FileSystemError(
                    "Requested path is not a regular file."
                )

            if file_stat.st_size > self.max_read_size:
                raise FileSystemError(
                    "File exceeds the maximum allowed read size."
                )

            content = file_path.read_bytes()

            if len(content) > self.max_read_size:
                raise FileSystemError(
                    "File exceeds the maximum allowed read size."
                )

            if b"\x00" in content:
                raise FileSystemError(
                    "Binary files are not supported."
                )

            try:
                return content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise FileSystemError(
                    "File is not valid UTF-8 text."
                ) from exc

        except PathValidationError as exc:
            raise FileSystemError(
                f"Invalid file path: {exc}"
            ) from exc

        except OSError as exc:
            raise FileSystemError(
                f"Unable to read file: {exc}"
            ) from exc

    def get_info(
        self,
        relative_path: str = "",
        *,
        agent_name: str,
    ) -> dict[str, Any]:
        """Return basic information about a workspace item."""
        self._require_permission(agent_name, FilesystemPermission.READ)
        try:
            item = self.validator.resolve_path(
                relative_path,
                allow_root=True,
                must_exist=True,
            )

            item_stat = item.stat()

            if stat.S_ISDIR(item_stat.st_mode):
                item_type = "directory"
            elif stat.S_ISREG(item_stat.st_mode):
                item_type = "file"
            else:
                raise FileSystemError(
                    "Unsupported filesystem object."
                )

            return {
                "name": item.name or self.validator.workspace_root.name,
                "path": (
                    item.relative_to(
                        self.validator.workspace_root
                    ).as_posix()
                    if item != self.validator.workspace_root
                    else ""
                ),
                "type": item_type,
                "size": (
                    item_stat.st_size
                    if item_type == "file"
                    else None
                ),
                "modified_at": item_stat.st_mtime,
            }

        except (OSError, PathValidationError) as exc:
            raise FileSystemError(
                f"Unable to get item information: {exc}"
            ) from exc

    def create_file(
        self,
        relative_path: str,
        content: str,
        *,
        agent_name: str,
    ) -> dict[str, Any]:
        """
        Create a new UTF-8 text file.

        Existing files are never overwritten.
        Parent directories must already exist.
        """
        self._require_permission(agent_name, FilesystemPermission.CREATE)
        if not isinstance(content, str):
            raise FileSystemError("Content must be a string.")

        encoded_content = content.encode("utf-8")

        if len(encoded_content) > self.max_write_size:
            raise FileSystemError(
                "Content exceeds the maximum allowed write size."
            )

        try:
            file_path = self.validator.resolve_path(relative_path)

            if file_path.exists():
                raise FileSystemError(
                    "File already exists. Use write_file to update it."
                )

            parent = self._resolve_parent(file_path)

            if not parent.is_dir():
                raise FileSystemError(
                    "Parent path is not a directory."
                )

            # Exclusive creation prevents accidental overwriting.
            with file_path.open("x", encoding="utf-8", newline="") as file:
                file.write(content)

            return {
                "path": relative_path,
                "size": len(encoded_content),
                "sha256": self._calculate_hash(encoded_content),
                "status": "created",
            }

        except PathValidationError as exc:
            raise FileSystemError(
                f"Invalid file path: {exc}"
            ) from exc

        except FileSystemError:
            raise

        except OSError as exc:
            raise FileSystemError(
                f"Unable to create file: {exc}"
            ) from exc

    def write_file(
        self,
        relative_path: str,
        content: str,
        expected_sha256: str,
        *,
        agent_name: str,
    ) -> dict[str, Any]:
        """
        Update an existing UTF-8 text file.

        The update is rejected if its current SHA-256 hash differs
        from the hash supplied by the caller.
        """
        self._require_permission(agent_name, FilesystemPermission.WRITE)
        if not isinstance(content, str):
            raise FileSystemError("Content must be a string.")

        if not isinstance(expected_sha256, str):
            raise FileSystemError(
                "Expected SHA-256 hash is required."
            )

        if len(expected_sha256) != 64:
            raise FileSystemError(
                "Invalid expected SHA-256 hash."
            )

        encoded_content = content.encode("utf-8")

        if len(encoded_content) > self.max_write_size:
            raise FileSystemError(
                "Content exceeds the maximum allowed write size."
            )

        temporary_path: Path | None = None

        try:
            file_path = self.validator.resolve_path(
                relative_path,
                must_exist=True,
            )

            if not file_path.is_file():
                raise FileSystemError(
                    "Requested path is not a regular file."
                )

            current_content = file_path.read_bytes()

            if len(current_content) > self.max_write_size:
                raise FileSystemError(
                    "Existing file exceeds the maximum allowed size."
                )

            current_hash = self._calculate_hash(current_content)

            if current_hash.lower() != expected_sha256.lower():
                raise FileSystemError(
                    "File has changed. Read it again before updating."
                )

            if b"\x00" in current_content:
                raise FileSystemError(
                    "Binary files cannot be updated."
                )

            try:
                current_content.decode("utf-8")
            except UnicodeDecodeError as exc:
                raise FileSystemError(
                    "File is not valid UTF-8 text."
                ) from exc

            # Write to a temporary file in the same directory.
            # os.replace is used only after the new content is complete.
            with tempfile.NamedTemporaryFile(
                mode="wb",
                dir=file_path.parent,
                prefix=".agent_tmp_",
                suffix=".tmp",
                delete=False,
            ) as temporary_file:
                temporary_path = Path(temporary_file.name)
                temporary_file.write(encoded_content)
                temporary_file.flush()
                os.fsync(temporary_file.fileno())

            # Revalidate immediately before replacement.
            checked_path = self.validator.resolve_path(
                relative_path,
                must_exist=True,
            )

            if checked_path != file_path:
                raise FileSystemError(
                    "File path changed during the update."
                )

            latest_content = checked_path.read_bytes()

            if self._calculate_hash(latest_content) != current_hash:
                raise FileSystemError(
                    "File changed during the update."
                )

            os.replace(temporary_path, file_path)
            temporary_path = None

            return {
                "path": relative_path,
                "size": len(encoded_content),
                "sha256": self._calculate_hash(encoded_content),
                "status": "updated",
            }

        except PathValidationError as exc:
            raise FileSystemError(
                f"Invalid file path: {exc}"
            ) from exc

        except FileSystemError:
            raise

        except OSError as exc:
            raise FileSystemError(
                f"Unable to update file: {exc}"
            ) from exc

        finally:
            if temporary_path is not None:
                try:
                    temporary_path.unlink(missing_ok=True)
                except OSError:
                    pass

    def create_directory(
        self,
        relative_path: str,
        *,
        agent_name: str,
    ) -> dict[str, str]:
        """
        Create one directory.

        Parent directories must already exist.
        Existing directories are not overwritten.
        """
        self._require_permission(agent_name, FilesystemPermission.CREATE)
        try:
            directory = self.validator.resolve_path(relative_path)

            parent = self._resolve_parent(directory)

            if not parent.is_dir():
                raise FileSystemError(
                    "Parent path is not a directory."
                )

            directory.mkdir(exist_ok=False)

            return {
                "path": relative_path,
                "status": "created",
            }

        except PathValidationError as exc:
            raise FileSystemError(
                f"Invalid directory path: {exc}"
            ) from exc

        except FileSystemError:
            raise

        except OSError as exc:
            raise FileSystemError(
                f"Unable to create directory: {exc}"
            ) from exc


    def get_directory_tree(
        self,
        relative_path: str = "",
        *,
        agent_name: str,
    ) -> dict[str, Any]:
        """
        Return a bounded recursive view of a workspace directory.

        Depth zero is the requested root. Directories at the maximum
        depth are included, but their contents are not expanded.
        The entry limit applies globally to all descendants, excluding
        the requested root itself.
        """
        self._require_permission(agent_name, FilesystemPermission.READ)

        try:
            root = self.validator.resolve_path(
                relative_path,
                allow_root=True,
                must_exist=True,
            )

            if not root.is_dir():
                raise FileSystemError(
                    "Requested path is not a directory."
                )

            entry_count = 0
            globally_truncated = False

            def visible_entries(directory: Path):
                # Validate and filter before selecting a bounded,
                # deterministic alphabetical prefix.
                def valid_candidates():
                    for item in directory.iterdir():
                        if (
                            not ALLOW_HIDDEN_FILES
                            and PathValidator.is_hidden(item)
                        ):
                            continue

                        item_relative_path = item.relative_to(
                            self.validator.workspace_root
                        ).as_posix()

                        try:
                            validated = self.validator.resolve_path(
                                item_relative_path,
                                must_exist=True,
                            )
                            item_stat = validated.stat()
                        except (OSError, PathValidationError):
                            continue

                        if stat.S_ISDIR(item_stat.st_mode):
                            item_type = "directory"
                        elif stat.S_ISREG(item_stat.st_mode):
                            item_type = "file"
                        else:
                            continue

                        yield {
                            "name": item.name,
                            "path": item_relative_path,
                            "type": item_type,
                            "size": (
                                item_stat.st_size
                                if item_type == "file"
                                else None
                            ),
                            "_absolute_path": validated,
                        }

                remaining = max(1, MAX_TREE_ENTRIES - entry_count + 1)
                return heapq.nsmallest(
                    remaining,
                    valid_candidates(),
                    key=lambda item: item["name"].casefold(),
                )

            def build_node(
                directory: Path,
                node_path: str,
                depth: int,
            ) -> dict[str, Any]:
                nonlocal entry_count, globally_truncated

                node = {
                    "name": (
                        directory.name
                        if node_path
                        else self.validator.workspace_root.name
                    ),
                    "path": node_path,
                    "type": "directory",
                    "children": [],
                    "children_truncated": False,
                }

                if depth >= MAX_TREE_DEPTH:
                    if next(visible_entries(directory), None) is not None:
                        node["children_truncated"] = True
                        globally_truncated = True
                    return node

                for entry in visible_entries(directory):
                    if entry_count >= MAX_TREE_ENTRIES:
                        node["children_truncated"] = True
                        globally_truncated = True
                        break

                    entry_count += 1
                    absolute_path = entry.pop("_absolute_path")

                    if entry["type"] == "directory":
                        child = build_node(
                            absolute_path,
                            entry["path"],
                            depth + 1,
                        )
                        node["children"].append(child)
                    else:
                        node["children"].append(entry)

                    if globally_truncated and entry_count >= MAX_TREE_ENTRIES:
                        node["children_truncated"] = True
                        break

                return node

            tree = build_node(root, relative_path, 0)
            return {
                "tree": tree,
                "entry_count": entry_count,
                "max_depth": MAX_TREE_DEPTH,
                "max_entries": MAX_TREE_ENTRIES,
                "truncated": globally_truncated,
            }

        except (OSError, PathValidationError) as exc:
            raise FileSystemError(
                f"Unable to build directory tree: {exc}"
            ) from exc
