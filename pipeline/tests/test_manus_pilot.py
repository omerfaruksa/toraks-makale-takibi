"""Manus denemesi için ağsız testler."""
from __future__ import annotations

import io
import sys
import traceback
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import manus_pilot as pilot  # noqa: E402


class ManusPilotTests(unittest.TestCase):
    def test_single_private_task_and_structured_result(self):
        requests = []

        def fake_request(_key, endpoint, **kwargs):
            requests.append((endpoint, kwargs))
            if endpoint == "task.create":
                return {"task_id": "test-id"}
            if endpoint == "task.detail":
                return {"task": {"status": "stopped", "credit_usage": 7}}
            if endpoint == "task.listMessages":
                return {"messages": [{
                    "type": "structured_output_result",
                    "structured_output_result": {"success": True, "value": {"records": [
                        {"id": "1", "interest": "dogrudan"},
                        {"id": "2", "interest": "konu_disi"},
                    ]}},
                }]}
            self.fail(f"unexpected endpoint {endpoint}")

        with patch.object(pilot, "request", side_effect=fake_request):
            rows, credits = pilot.run("test-key")
        self.assertEqual(len(rows), 2)
        self.assertEqual(credits, 7)
        self.assertEqual([name for name, _ in requests], ["task.create", "task.detail", "task.listMessages"])
        payload = requests[0][1]["payload"]
        self.assertTrue(payload["clear_connectors"])
        self.assertEqual(payload["share_visibility"], "private")
        self.assertEqual(payload["agent_profile"], "lite")

    def test_timeout_attempts_to_stop_the_task(self):
        with patch.object(pilot, "request", side_effect=[
                {"task_id": "test-id"}, {"ok": True},
        ]) as request, patch.object(pilot.time, "monotonic", side_effect=[0, 181]):
            with self.assertRaisesRegex(RuntimeError, "zaman aşımı"):
                pilot.run("test-key")
        self.assertEqual(request.call_args_list[-1].args[1], "task.stop")

    def test_new_task_waiting_without_event_is_polled(self):
        result = {"records": [
            {"id": "1", "interest": "dogrudan"},
            {"id": "2", "interest": "konu_disi"},
        ]}
        with patch.object(pilot, "request", side_effect=[
                {"task_id": "test-id"},
                {"task": {"status": "waiting"}}, {"messages": []},
                {"task": {"status": "stopped", "credit_usage": 7}},
                {"messages": [{"type": "structured_output_result",
                               "structured_output_result": {"success": True, "value": result}}]},
        ]) as request, patch.object(pilot.time, "sleep"):
            rows, credits = pilot.run("test-key")
        self.assertEqual(rows, result["records"])
        self.assertEqual(credits, 7)
        self.assertNotIn("task.stop", [call.args[1] for call in request.call_args_list])

    def test_confirmed_waiting_event_stops_without_confirming(self):
        with patch.object(pilot, "request", side_effect=[
                {"task_id": "test-id"},
                {"task": {"status": "waiting"}},
                {"messages": [{"type": "status_update", "status_update": {
                    "agent_status": "waiting",
                    "status_detail": {"waiting_for_event_type": "apiHighCreditNotice"},
                }}]},
                {"ok": True},
        ]) as request:
            with self.assertRaisesRegex(RuntimeError, "apiHighCreditNotice"):
                pilot.run("test-key")
        self.assertEqual([call.args[1] for call in request.call_args_list],
                         ["task.create", "task.detail", "task.listMessages", "task.stop"])

    def test_waiting_event_does_not_log_untrusted_details(self):
        with patch.object(pilot, "request", return_value={"messages": [{
                "type": "status_update", "status_update": {
                    "agent_status": "waiting", "status_detail": {
                        "waiting_for_event_type": "sensitive information!",
                    },
                },
        }]}):
            self.assertEqual(pilot.waiting_reason("test-key", "test-id"), "nedeni bildirilmedi")

    def test_failed_or_incomplete_structured_output_is_not_accepted(self):
        with self.assertRaisesRegex(RuntimeError, "geçersiz veya eksik"):
            pilot.validate({"records": [{"id": "1", "interest": "dogrudan"}]})
        with patch.object(pilot, "request", return_value={"messages": [{
                "type": "structured_output_result",
                "structured_output_result": {"success": False, "value": {"records": []}},
        }]}):
            with self.assertRaisesRegex(RuntimeError, "çıktı üretemedi"):
                pilot.output_result("test-key", "test-id")

    def test_http_errors_do_not_expose_the_api_key(self):
        def fail(req, timeout):
            raise urllib.error.HTTPError(req.full_url, 403, "test-secret", None, io.BytesIO())

        with patch.object(pilot.urllib.request, "urlopen", side_effect=fail):
            with self.assertRaisesRegex(RuntimeError, "HTTP 403") as error:
                pilot.request("test-secret", "task.detail")
        self.assertNotIn("test-secret", "".join(traceback.format_exception(error.exception)))

    def test_create_failure_is_not_retried(self):
        with patch.object(pilot, "request", side_effect=RuntimeError("network error")) as request:
            with self.assertRaisesRegex(RuntimeError, "görev oluşturulmuş olabilir"):
                pilot.run("test-key")
        self.assertEqual(request.call_count, 1)


if __name__ == "__main__":
    unittest.main()
