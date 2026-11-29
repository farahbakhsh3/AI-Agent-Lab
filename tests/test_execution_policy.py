import unittest

from app.core.execution_policy import ExecutionBlockedError, ExecutionPolicy


class ExecutionPolicyTests(unittest.TestCase):
    def test_execution_is_disabled_by_default(self):
        capabilities = ExecutionPolicy().capabilities()
        self.assertFalse(capabilities['enabled'])
        self.assertFalse(capabilities['isolation_ready'])
        self.assertFalse(capabilities['docker_required'])
        self.assertFalse(capabilities['wsl2_required'])

    def test_execution_fails_closed_even_if_flag_is_true(self):
        with self.assertRaises(ExecutionBlockedError):
            ExecutionPolicy(enabled=True).require_execution()

    def test_capabilities_explain_why_execution_is_blocked(self):
        self.assertIn('blocked', ExecutionPolicy().capabilities()['reason'].lower())
