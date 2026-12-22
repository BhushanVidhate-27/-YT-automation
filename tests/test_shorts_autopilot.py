from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from shorts_autopilot import lane_final, lane_outcome


class AutopilotTests(unittest.TestCase):
    def test_public_receipt_required_and_skip_is_not_delivery(self):
        with tempfile.TemporaryDirectory() as root:
            receipt = Path(root) / "receipt.json"
            with self.assertRaises(ValueError):
                lane_outcome(receipt, publish="success")
            receipt.write_text('{"id":"AbCdEf_1234","privacy":"public","url":"https://www.youtube.com/watch?v=AbCdEf_1234"}')
            self.assertEqual(lane_outcome(receipt, publish="success")[0], "published")
            with self.assertRaises(ValueError):
                lane_outcome(receipt, publish="skipped")

    def test_retry_requires_checkpoint_and_uploader_never_started(self):
        for publish, cache, saved in [("success","success",True),("failure","success",True),
                                       ("skipped","failure",True),("skipped","success",False)]:
            with self.subTest(publish=publish,cache=cache,saved=saved), self.assertRaises(ValueError):
                lane_outcome(Path("ignored"), "transient", publish, cache, saved)
        self.assertEqual(lane_outcome(Path("ignored"), "transient", "skipped", "success", True),
                         ("transient", None))

    def test_quota_and_editorial_holds_do_not_retry_or_upgrade_receipts(self):
        for hold in ("deferred", "review_required", "inventory_exhausted"):
            self.assertEqual(lane_outcome(Path("ignored"), hold, "skipped"), (hold, None))
            self.assertEqual(lane_final(hold, "published"),hold)

    def test_second_transient_does_not_loop(self):
        self.assertEqual(lane_final("transient","transient"), "retry exhausted")
        self.assertEqual(lane_final("transient","published"), "published")
        self.assertNotEqual(lane_final("", "published"), "published")

    def test_workflow_is_native_sequential_and_opt_in(self):
        root=Path(__file__).resolve().parents[1]
        flow=(root/".github/workflows/shorts-autopilot.yml").read_text()
        self.assertIn("schedule:",flow)
        self.assertIn("vars.SHORTS_AUTOPILOT_ENABLED == 'true'",flow)
        self.assertIn("needs: [en, en_retry]",flow)
        self.assertIn("needs.hi.outputs.autopilot_outcome == 'transient'",flow)
        self.assertEqual(flow.count("retry_pass: true"),2)
        self.assertNotIn("workflow_run:",flow)
        self.assertNotIn("actions: write",flow)

    def test_autopilot_yaml_calls_valid_reusable_contracts(self):
        import yaml
        root=Path(__file__).resolve().parents[1]/".github/workflows"
        flow=yaml.load((root/"shorts-autopilot.yml").read_text(),Loader=yaml.BaseLoader)
        self.assertEqual(set(flow["on"]),{"schedule"})
        for job in ("en","en_retry","hi","hi_retry"):
            call=flow["jobs"][job]
            target=root/Path(call["uses"]).name
            api=yaml.load(target.read_text(),Loader=yaml.BaseLoader)["on"]["workflow_call"]
            self.assertTrue(set(call["with"]).issubset(api["inputs"]))
            self.assertIn("autopilot_outcome",api["outputs"])
        self.assertEqual(flow["jobs"]["hi"]["needs"],["en","en_retry"])

    def test_quota_stops_after_first_provider_error_but_503_is_bounded(self):
        from gemini_fallback import generate_json, ProviderUnavailable
        from production_policy import RetryLater, TransientShortsError
        with patch.dict("os.environ",{"SHORTS_UNATTENDED":"true","MANUAL_FULL_PIPELINE":"true"}):
            for status, expected, attempts in [(429,RetryLater,1),(503,TransientShortsError,2)]:
                with patch("gemini_fallback._generate_json",side_effect=ProviderUnavailable(f"HTTP {status}")) as client, patch("gemini_fallback.time.sleep"):
                    with self.assertRaises(expected):
                        generate_json("instruction","prompt")
                    self.assertEqual(client.call_count,attempts)

    def test_scene_repair_requires_checkpoint_and_is_exhausted_after_recovery(self):
        from production_policy import failure_state, SceneRepairPending
        with patch.dict("os.environ",{"SHORTS_UNATTENDED":"true","SHORTS_SCENE_RETRY_PASS":"false"}):
            self.assertEqual(failure_state(SceneRepairPending("scene rejected")), "scene_repair")
        with patch.dict("os.environ",{"SHORTS_UNATTENDED":"true","SHORTS_SCENE_RETRY_PASS":"true"}):
            self.assertEqual(failure_state(SceneRepairPending("scene rejected")), "review_required")
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            lane_outcome(Path("unused"), "scene_repair", "skipped", "success", False)
        self.assertEqual(lane_outcome(Path("unused"), "scene_repair", "skipped", "success", True),
                         ("scene_repair", None))
        self.assertEqual(lane_final("scene_repair","review_required"), "review_required")
