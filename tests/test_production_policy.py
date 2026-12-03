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

class ExecutionTests(unittest.TestCase):
    def test_typed_hold_blocks_delivery(self):
        import os,tempfile
        from pathlib import Path
        from unittest.mock import patch
        from production_policy import execute
        with tempfile.TemporaryDirectory() as root:
            env=Path(root)/"env"
            with patch.dict(os.environ,{"GITHUB_ENV":str(env)},clear=True),patch("production_policy.runpy.run_path",side_effect=RetryLater("queued")):
                self.assertEqual(execute("kaggle_image.py",[]),"deferred")
            self.assertEqual(env.read_text(),"PRODUCTION_HOLD=deferred\n")
    def test_unexpected_error_stays_failed(self):
        from unittest.mock import patch
        from production_policy import execute
        with patch("production_policy.runpy.run_path",side_effect=ValueError("bug")):
            with self.assertRaises(ValueError):execute("documentary_v2.py",[])
