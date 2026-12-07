from __future__ import annotations

import json
import logging
import unittest
from io import StringIO

from data_agent.observability.audit import AuditEvent, JsonAuditLogger


class AuditTests(unittest.TestCase):
    def test_json_audit_record_contains_metadata_not_raw_data(self) -> None:
        stream = StringIO()
        handler = logging.StreamHandler(stream)
        logger = logging.getLogger("test.audit.safe")
        logger.handlers.clear()
        logger.setLevel(logging.INFO)
        logger.addHandler(handler)
        JsonAuditLogger(logger).emit(
            AuditEvent(
                subject_ref="subject-ref",
                tenant_ref="tenant-ref",
                action="sql.execute",
                policy_version="v1",
                query_fingerprint="abc123",
                row_count=3,
            )
        )
        payload = json.loads(stream.getvalue())
        self.assertEqual(payload["row_count"], 3)
        self.assertNotIn("sql", payload)
        self.assertNotIn("prompt", payload)
        self.assertNotIn("rows", payload)


if __name__ == "__main__":
    unittest.main()
