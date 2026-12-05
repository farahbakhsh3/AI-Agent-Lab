import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.audit_service import AuditService
from app.database.db import Base


class AuditServiceTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.session = sessionmaker(self.engine)()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def test_records_and_filters_events(self):
        first = AuditService.record(
            self.session,
            event_type="artifact.approved",
            entity_type="code_artifact",
            entity_id=12,
            details={"path": "src/main.py", "sha256": "a" * 64},
        )
        AuditService.record(
            self.session, event_type="backup.created",
            entity_type="backup_snapshot", entity_id=7,
        )
        self.assertEqual(first["actor"], "local_user_unverified")
        self.assertEqual(first["entity_id"], "12")
        self.assertEqual(first["details"]["path"], "src/main.py")
        events = AuditService.list_events(self.session, event_type="artifact.approved")
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["id"], first["id"])

    def test_rejects_unapproved_detail_fields(self):
        with self.assertRaises(ValueError):
            AuditService.record(
                self.session, event_type="test.event", entity_type="test",
                details={"secret": "must-not-be-recorded"},
            )

    def test_rejects_oversized_details(self):
        with self.assertRaises(ValueError):
            AuditService.record(
                self.session, event_type="test.event", entity_type="test",
                details={"payload": "x" * 5000},
            )


if __name__ == "__main__":
    unittest.main()
