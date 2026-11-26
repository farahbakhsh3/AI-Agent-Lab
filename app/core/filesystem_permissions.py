
from dataclasses import dataclass, field


class PermissionError(Exception):
    """Raised when an agent lacks the required permission."""


class FilesystemPermission:
    READ = "filesystem.read"
    CREATE = "filesystem.create"
    WRITE = "filesystem.write"

    ALL = {
        READ,
        CREATE,
        WRITE,
    }


@dataclass
class PermissionManager:
    """
    Manage filesystem permissions for registered agents.

    Agents have no permissions by default.
    """

    _permissions: dict[str, set[str]] = field(
        default_factory=dict
    )

    def grant(
        self,
        agent_name: str,
        permissions: set[str],
    ) -> None:
        """Grant permissions to an agent."""

        self._validate_agent_name(agent_name)
        self._validate_permissions(permissions)

        current = self._permissions.setdefault(
            agent_name,
            set(),
        )

        current.update(permissions)

    def revoke(
        self,
        agent_name: str,
        permissions: set[str] | None = None,
    ) -> None:
        """
        Revoke selected permissions.

        If permissions is None, revoke all permissions.
        """

        self._validate_agent_name(agent_name)

        if agent_name not in self._permissions:
            return

        if permissions is None:
            self._permissions.pop(agent_name)
            return

        self._validate_permissions(permissions)

        self._permissions[agent_name].difference_update(
            permissions
        )

        if not self._permissions[agent_name]:
            self._permissions.pop(agent_name)

    def has_permission(
        self,
        agent_name: str,
        permission: str,
    ) -> bool:
        """Check whether an agent has a specific permission."""

        self._validate_agent_name(agent_name)

        if permission not in FilesystemPermission.ALL:
            raise PermissionError(
                f"Unknown permission: {permission}"
            )

        return permission in self._permissions.get(
            agent_name,
            set(),
        )

    def require(
        self,
        agent_name: str,
        permission: str,
    ) -> None:
        """Raise PermissionError if access is not allowed."""

        if not self.has_permission(agent_name, permission):
            raise PermissionError(
                f"Agent '{agent_name}' does not have "
                f"permission '{permission}'."
            )

    def get_permissions(
        self,
        agent_name: str,
    ) -> set[str]:
        """Return a copy of an agent's permissions."""

        self._validate_agent_name(agent_name)

        return self._permissions.get(
            agent_name,
            set(),
        ).copy()

    def _validate_agent_name(self, agent_name: str) -> None:
        if not isinstance(agent_name, str) or not agent_name.strip():
            raise PermissionError(
                "Agent name must be a non-empty string."
            )

    @staticmethod
    def _validate_permissions(
        permissions: set[str],
    ) -> None:
        if not isinstance(permissions, set):
            raise PermissionError(
                "Permissions must be provided as a set."
            )

        invalid = permissions - FilesystemPermission.ALL

        if invalid:
            raise PermissionError(
                f"Unknown permissions: {sorted(invalid)}"
            )
