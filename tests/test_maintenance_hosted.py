"""The hosted agent spends one work unit on conflicts before issue repair."""

from contextlib import ExitStack, redirect_stdout
from io import StringIO
from types import SimpleNamespace
import sys
import unittest
from unittest.mock import Mock, patch

import maintenance_hosted as hosted


class HostedAgentRoutingTests(unittest.TestCase):
    def setUp(self):
        self.session = SimpleNamespace(record={}, measurements=None)
        self.calls = Mock()
        self.residual = Mock(return_value=False)
        self.calls.attach_mock(self.residual, "residual")

    def invoke(self, role):
        with ExitStack() as stack:
            stack.enter_context(patch.object(hosted, "Session", return_value=self.session))
            stack.enter_context(patch.dict(sys.modules, {
                "merge_conflict_hosted": SimpleNamespace(scheduled_residual=self.residual),
            }))
            issue = stack.enter_context(patch("issue_lifecycle_workflow.scheduled_repair"))
            writer = stack.enter_context(patch("maintenance_delivery.scheduled"))
            closer = stack.enter_context(patch("issue_lifecycle_coordinator.scheduled_closure"))
            self.calls.attach_mock(issue, "issue")
            self.calls.attach_mock(writer, "writer")
            self.calls.attach_mock(closer, "closer")
            output = stack.enter_context(redirect_stdout(StringIO()))
            code = hosted.main([role])
            return code, output.getvalue()

    def test_one_residual_prevents_a_second_issue_attempt(self):
        self.residual.return_value = True
        code, _ = self.invoke("agent")
        self.assertEqual(code, 0)
        self.assertEqual([call[0] for call in self.calls.mock_calls], ["residual"])
        self.residual.assert_called_once_with(self.session)

    def test_no_eligible_residual_preserves_issue_repair(self):
        code, _ = self.invoke("agent")
        self.assertEqual(code, 0)
        self.assertEqual([call[0] for call in self.calls.mock_calls], ["residual", "issue"])
        self.calls.issue.assert_called_once_with(self.session)

    def test_invalid_conflict_commission_holds_without_issue_fallback(self):
        self.residual.side_effect = ValueError("unverified conflict commission")
        code, output = self.invoke("agent")
        self.assertEqual(code, 1)
        self.assertIn("F03 held", output)
        self.assertNotIn("unverified conflict commission", output)
        self.assertEqual([call[0] for call in self.calls.mock_calls], ["residual"])

    def test_writer_does_not_invoke_a_coding_model(self):
        code, _ = self.invoke("writer")
        self.assertEqual(code, 0)
        self.assertEqual([call[0] for call in self.calls.mock_calls], ["writer"])

    def test_closer_does_not_invoke_a_coding_model(self):
        code, _ = self.invoke("close")
        self.assertEqual(code, 0)
        self.assertEqual([call[0] for call in self.calls.mock_calls], ["closer"])

    def test_recovery_remains_separate_from_inference(self):
        self.session.record = {"recovery": {"repository_id": 11, "head": "a" * 40}}
        self.session.recover = Mock()
        code, _ = self.invoke("writer")
        self.assertEqual(code, 0)
        self.session.recover.assert_called_once_with()
        self.assertEqual(self.calls.mock_calls, [])


if __name__ == "__main__":
    unittest.main()
