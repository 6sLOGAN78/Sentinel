"""Smoke checks fail on missing, late or mismatched observations."""

import io
import json
import unittest
from unittest.mock import Mock, patch

from k8s_common import K8sError
from k8s_smoke import check_acceptance, connected, delivery_frames, get_verified_alert, verify_alert


class SmokeTests(unittest.TestCase):
    def test_ingest_must_ack_the_exact_ids(self):
        result = {"accepted_count": 1, "rejected_count": 0, "event_ids": ["event"], "request_id": "request"}
        check_acceptance(202, result, ["event"])
        for status, value in ((503, result), (202, dict(result, event_ids=["other"])),
                              (202, dict(result, accepted_count=True)), (202, {})):
            with self.subTest(status=status), self.assertRaises(K8sError):
                check_acceptance(status, value, ["event"])

    def test_sse_must_flush_connection_comment_before_sending_events(self):
        response = Mock()
        response.status = 200
        response.getheader.return_value = "text/event-stream"
        response.readline.side_effect = [b": connected\n", b"\n"]
        connected(response)
        response.readline.side_effect = [b": heartbeat\n", b"\n"]
        with self.assertRaisesRegex(K8sError, "flush"):
            connected(response)
        response.status = 401
        with self.assertRaisesRegex(K8sError, "admit"):
            connected(response)

    def test_only_complete_sequence_matched_sse_frames_count(self):
        body = json.dumps({"seq": "7", "alert": {"alert_id": "fixture"}}).encode()
        frames = list(delivery_frames(io.BytesIO(b": heartbeat\n\nid: 7\nevent: alert\ndata: " + body + b"\n\n")))
        self.assertEqual(frames[0]["alert"]["alert_id"], "fixture")
        with self.assertRaises(K8sError):
            list(delivery_frames(io.BytesIO(b"id: 8\nevent: alert\ndata: " + body + b"\n\n")))
        with self.assertRaises(K8sError):
            list(delivery_frames(io.BytesIO(b"id: 7\nevent: alert\ndata: " + body)))

    def test_rule_evidence_and_tenant_are_independently_required(self):
        want = {"alert_id": "fixture", "tenant_id": "demo", "rule_id": "AUTH_BRUTE_FORCE",
                "sample_event_ids": ["A", "B"], "event_count": 2}
        outcome = {
            "workflow": want, "detection": want,
            "evidence": [{"event_id": "A", "tenant_id": "demo"}, {"event_id": "B", "tenant_id": "demo"}],
            "missing_evidence_ids": [],
        }
        self.assertTrue(verify_alert(outcome, want))
        for key, value in (("evidence", []), ("missing_evidence_ids", ["B"]),
                           ("detection", dict(want, rule_id="OTHER")),
                           ("workflow", dict(want, tenant_id="another"))):
            with self.subTest(key=key), self.assertRaises(K8sError):
                verify_alert(dict(outcome, **{key: value}), want)

    def test_alert_evidence_can_lag_delivery_but_must_converge_exactly(self):
        want = {"alert_id": "fixture", "tenant_id": "demo", "rule_id": "PORT_SCAN",
                "sample_event_ids": ["A", "B"], "event_count": 2}
        first = {"event_id": "A", "tenant_id": "demo"}
        second = {"event_id": "B", "tenant_id": "demo"}
        partial = {"workflow": want, "detection": want, "evidence": [first], "missing_evidence_ids": ["B"]}
        complete = dict(partial, evidence=[first, second], missing_evidence_ids=[])
        self.assertFalse(verify_alert(partial, want))
        api = Mock()
        api.request.side_effect = [(200, partial), (200, complete)]
        with patch("k8s_smoke.poll", side_effect=lambda _, seconds, observe: observe() or observe()):
            self.assertEqual(get_verified_alert(api, "fixture", want, 30), complete)
        self.assertEqual(api.request.call_count, 2)
        with self.assertRaises(K8sError):
            verify_alert(dict(partial, missing_evidence_ids=["unrelated"]), want)
