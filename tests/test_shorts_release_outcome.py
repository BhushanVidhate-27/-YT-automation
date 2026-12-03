import json
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from shorts_release_outcome import confirmed_public_url

ROOT=Path(__file__).resolve().parents[1]
URL="https://www.youtube.com/watch?v=AbCdEf_1234"
RECEIPT={"id":"AbCdEf_1234","privacy":"public","url":URL}


class ShortsReleaseOutcomeTests(unittest.TestCase):
    def test_fresh_and_existing_public_receipts(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"receipt.json"
            p.write_text(json.dumps(RECEIPT))
            self.assertEqual(confirmed_public_url(p,publish_outcome="success"),URL)
            self.assertEqual(confirmed_public_url(p,hold="already_published",publish_outcome="skipped"),URL)

    def test_held_or_skipped_delivery_cannot_reuse_an_old_receipt(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"receipt.json"
            p.write_text(json.dumps(RECEIPT))
            for held in ("review_required","deferred"):
                with self.subTest(held=held), self.assertRaisesRegex(ValueError,held):
                    confirmed_public_url(p,hold=held,publish_outcome="success")
            with self.assertRaisesRegex(ValueError,"did not succeed"):
                confirmed_public_url(p,publish_outcome="skipped")

    def test_receipt_must_be_public_and_match_youtube_video(self):
        with TemporaryDirectory() as td:
            p=Path(td)/"receipt.json"
            for receipt in (None,{}, {**RECEIPT,"privacy":"private"},
                            {**RECEIPT,"url":"https://example.invalid/video"}):
                p.write_text(json.dumps(receipt))
                with self.subTest(receipt=receipt), self.assertRaises(ValueError):
                    confirmed_public_url(p,publish_outcome="success")

    def test_workflow_entrypoint_is_red_for_held_or_missing_receipt(self):
        with TemporaryDirectory() as td:
            def check(hold):
                return subprocess.run([sys.executable,str(ROOT/"shorts_release_outcome.py")],
                    cwd=td,env={**os.environ,"PRODUCTION_HOLD":hold,"PUBLISH_STEP_OUTCOME":"success"},
                    capture_output=True,text=True)
            self.assertEqual(check("review_required").returncode,1)
            self.assertEqual(check("").returncode,1)
            d=Path(td)/"short_output"
            d.mkdir()
            (d/"manual_published.json").write_text(json.dumps(RECEIPT))
            result=check("")
            self.assertEqual(result.returncode,0,result.stderr)
            self.assertIn(URL,result.stdout)

    def test_both_public_jobs_check_receipt_before_saving_recovery_cache(self):
        for lang in ("es","hs"):
            yml=(ROOT/f".github/workflows/{lang}.yml").read_text()
            gate=yml.split("      - name: Require verified receipt for public Shorts",1)[1]
            check=gate.split("      - name: Preserve Shorts assets after interruption",1)[0]
            self.assertIn("env.MANUAL_PUBLIC_RELEASE == 'true'",check)
            self.assertIn("steps.publish_short.outcome",check)
            self.assertIn("python -u shorts_release_outcome.py",check)
        wrapper=(ROOT/".github/workflows/shorts-both-channels.yml").read_text()
        self.assertNotIn("gh run rerun",wrapper)
        self.assertNotIn("  push:",wrapper)
        self.assertIn("  workflow_dispatch:",wrapper)
