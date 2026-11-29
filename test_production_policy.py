import unittest
from production_policy import failure_state, provider_action

class RetryLater(RuntimeError): pass
class PromptBlocked(RuntimeError): pass

class ProductionPolicyTests(unittest.TestCase):
    def test_provider(self):
        for code, expected in [(400,"review_required"),(422,"review_required"),(401,"credentials_required"),(403,"credentials_required"),(429,"deferred"),(503,"deferred"),(404,"failed")]:
            self.assertEqual(provider_action(code),expected)
    def test_failure(self):
        self.assertEqual(failure_state(PromptBlocked("safety")),"review_required")
        self.assertEqual(failure_state(RetryLater("queued")),"deferred")
        self.assertEqual(failure_state(RuntimeError("HTTP 403")),"credentials_required")
        self.assertEqual(failure_state(RuntimeError("unexpected")),"failed")

if __name__=="__main__": unittest.main()
