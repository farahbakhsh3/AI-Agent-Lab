
import unittest

from app.core.filesystem_permissions import (
    PermissionManager,
    PermissionError,
    FilesystemPermission,
)


class TestPermissionManager(unittest.TestCase):

    def setUp(self) -> None:
        self.manager = PermissionManager()

    def test_agent_has_no_permission_by_default(self) -> None:
        self.assertEqual(
            self.manager.get_permissions("Developer"),
            set(),
        )

    def test_grant_permission(self) -> None:
        self.manager.grant(
            "Developer",
            {FilesystemPermission.READ},
        )

        self.assertTrue(
            self.manager.has_permission(
                "Developer",
                FilesystemPermission.READ,
            )
        )

    def test_grant_multiple_permissions(self) -> None:
        permissions = {
            FilesystemPermission.READ,
            FilesystemPermission.CREATE,
        }

        self.manager.grant("Developer", permissions)

        self.assertEqual(
            self.manager.get_permissions("Developer"),
            permissions,
        )

    def test_grant_does_not_remove_existing_permissions(self) -> None:
        self.manager.grant(
            "Developer",
            {FilesystemPermission.READ},
        )

        self.manager.grant(
            "Developer",
            {FilesystemPermission.WRITE},
        )

        self.assertEqual(
            self.manager.get_permissions("Developer"),
            {
                FilesystemPermission.READ,
                FilesystemPermission.WRITE,
            },
        )

    def test_revoke_specific_permission(self) -> None:
        self.manager.grant(
            "Developer",
            {
                FilesystemPermission.READ,
                FilesystemPermission.WRITE,
            },
        )

        self.manager.revoke(
            "Developer",
            {FilesystemPermission.WRITE},
        )

        self.assertEqual(
            self.manager.get_permissions("Developer"),
            {FilesystemPermission.READ},
        )

    def test_revoke_all_permissions(self) -> None:
        self.manager.grant(
            "Developer",
            {
                FilesystemPermission.READ,
                FilesystemPermission.CREATE,
            },
        )

        self.manager.revoke("Developer")

        self.assertEqual(
            self.manager.get_permissions("Developer"),
            set(),
        )

    def test_require_allowed_permission(self) -> None:
        self.manager.grant(
            "Developer",
            {FilesystemPermission.READ},
        )

        self.manager.require(
            "Developer",
            FilesystemPermission.READ,
        )

    def test_require_denied_permission(self) -> None:
        with self.assertRaises(PermissionError):
            self.manager.require(
                "Developer",
                FilesystemPermission.WRITE,
            )

    def test_unknown_permission_is_rejected(self) -> None:
        with self.assertRaises(PermissionError):
            self.manager.grant(
                "Developer",
                {"filesystem.delete"},
            )

    def test_unknown_permission_check_is_rejected(self) -> None:
        with self.assertRaises(PermissionError):
            self.manager.has_permission(
                "Developer",
                "filesystem.delete",
            )

    def test_empty_agent_name_is_rejected(self) -> None:
        with self.assertRaises(PermissionError):
            self.manager.grant(
                "",
                {FilesystemPermission.READ},
            )

    def test_permissions_are_returned_as_copy(self) -> None:
        self.manager.grant(
            "Developer",
            {FilesystemPermission.READ},
        )

        permissions = self.manager.get_permissions("Developer")
        permissions.clear()

        self.assertTrue(
            self.manager.has_permission(
                "Developer",
                FilesystemPermission.READ,
            )
        )

    def test_permissions_are_independent_between_agents(self) -> None:
        self.manager.grant(
            "Developer",
            {FilesystemPermission.WRITE},
        )

        self.assertFalse(
            self.manager.has_permission(
                "Tester",
                FilesystemPermission.WRITE,
            )
        )


if __name__ == "__main__":
    unittest.main()
