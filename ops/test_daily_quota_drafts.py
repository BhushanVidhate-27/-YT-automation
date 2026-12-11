import datetime as dt
import importlib.util
import os
from pathlib import Path
import unittest
from unittest.mock import patch
spec=importlib.util.spec_from_file_location("wave",Path(__file__).with_name("daily-quota-drafts.py"))
w=importlib.util.module_from_spec(spec)
spec.loader.exec_module(w)
class DailyQuotaTests(unittest.TestCase):
    def test_private_pan_timing_fits_without_weakening_default(self):
        from shorts_timing import plan
        raw=[4.45,4.425,4.675,4.2,4.425,4.975,5.625,6.525]
        with self.assertRaises(ValueError):
            plan(raw)
        fitted=plan(raw,max_clip_seconds=6)
        self.assertGreater(fitted[-1][0],120)
        self.assertLessEqual(sum(frames for frames,_ in fitted),59*24)
        for raw_seconds,(frames,tempo) in zip(raw,fitted):
            self.assertLessEqual(frames,144)
            self.assertTrue(.8<=tempo<=1.25)
            self.assertLessEqual(raw_seconds/tempo,frames/24+.00001)
        with self.assertRaises(ValueError):
            plan([4]*7+[7.6],max_clip_seconds=6)

    def test_parallel_accounts(self):
        with patch.dict(os.environ,{"CF_ACCOUNT_EN":"a"*32,"CF_ACCOUNT_HI":"b"*32,"CF_ACCOUNT_EXTRA":"c"*32,"CF_ACCOUNT_FOURTH":"d"*32,"DRIVE_ROOT_EN":"x","DRIVE_ROOT_HI":"y"}):
            w.verify_distinct()
        with patch.dict(os.environ,{"CF_ACCOUNT_EN":"a"*32,"CF_ACCOUNT_HI":"A"*32,"CF_ACCOUNT_EXTRA":"c"*32,"CF_ACCOUNT_FOURTH":"d"*32,"DRIVE_ROOT_EN":"x","DRIVE_ROOT_HI":"y"}):
            with self.assertRaises(RuntimeError):w.verify_distinct()
    def test_cutoff_and_stale(self):
        slot=dt.datetime(2026,11,30,22,30,tzinfo=w.UTC)
        marker={"utc_day":"2026-11-30","slot":"2026-11-30T22:30:00Z"}
        _,cutoff=w.window(marker,slot)
        self.assertEqual(cutoff,slot+dt.timedelta(hours=1))
        with self.assertRaises(RuntimeError):w.window(marker,cutoff)
        with self.assertRaises(RuntimeError):w.window(marker,slot+dt.timedelta(minutes=21))
    def test_provider_error_does_not_confuse_capacity_with_quota(self):
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429; 3036")), "exhausted")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429; 3040")), "temporary")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429")), "temporary")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 403")), "other")
    def test_account_pool(self):
        with patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"a"*32,"CLOUDFLARE_API_TOKEN":"one","CF_EXTRA_ACCOUNT_ID":"b"*32,"CF_EXTRA_API_TOKEN":"two"}):
            self.assertEqual(w.account_pool(),[("a"*32,"one"),("b"*32,"two")])
        with patch.dict(os.environ,{"CLOUDFLARE_ACCOUNT_ID":"a"*32,"CLOUDFLARE_API_TOKEN":"one","CF_EXTRA_ACCOUNT_ID":"a"*32,"CF_EXTRA_API_TOKEN":"two"}):
            with self.assertRaises(RuntimeError):w.account_pool()
    def test_no_analytics_query_or_balance_gate(self):
        source=Path(w.__file__).read_text()
        self.assertNotIn("overnight-quota-20261130.py",source)
        self.assertNotIn("quota.usage",source)
        self.assertNotIn("remaining_calls",source)
    def test_evening_start(self):
        slot=dt.datetime(2026,12,1,14,30,tzinfo=w.UTC)
        w.window({"utc_day":"2026-12-01","slot":"2026-12-01T14:30:00Z"},slot)
        with self.assertRaises(RuntimeError):
            w.window({"utc_day":"2026-12-01","slot":"2026-12-01T13:30:00Z"},slot)
    def test_native_schedule_slot(self):
        utc=w.UTC
        self.assertEqual(w.current_marker(dt.datetime(2026,12,1,14,37,tzinfo=utc)),{"utc_day":"2026-12-01","slot":"2026-12-01T14:30:00Z"})
        self.assertEqual(w.current_marker(dt.datetime(2026,12,1,22,45,tzinfo=utc))["slot"],"2026-12-01T22:30:00Z")
        for hour,minute in ((13,59),(14,29),(22,51),(23,30),(0,30)):
            skipped=w.current_marker(dt.datetime(2026,12,1,hour,minute,tzinfo=utc))
            self.assertTrue(skipped.get("skip"))
            self.assertIn("slot",skipped)
    def test_native_trigger_is_self_contained(self):
        workflow=(Path(w.__file__).parent.parent/".github/workflows/dec11-ancient-life-private-drafts.yml").read_text()
        self.assertNotIn("  schedule:",workflow)
        self.assertIn("branches: ['draft/ancient-life-dec11']",workflow)
        self.assertIn("DRAFT_WAVE_MARKER",workflow)
        self.assertNotIn("ops/daily-quota-wave.json",workflow)
        self.assertNotIn("CF_ANALYTICS_TOKEN",workflow)

    def test_failover_uses_same_request_and_preserves_completed_scene(self):
        pool=[("a","token-a"),("b","token-b")]
        states={a:{"exhausted":False,"attempts":0} for a,_ in pool}
        approved=["scene_0"]
        calls=[]
        request=("scene_1",b"reference")
        def invoke(account,token):
            calls.append((account,request))
            if account=="a":raise RuntimeError("Cloudflare reference-image API HTTP 429; 3036")
            return b"new-scene"
        result=w.request_with_fallback(pool,states.__getitem__,invoke,lambda:None,lambda:None,lambda:None)
        self.assertEqual(result,b"new-scene")
        self.assertEqual(calls,[("a",request),("b",request)])
        self.assertEqual(approved,["scene_0"])
        self.assertTrue(states["a"]["exhausted"])
        self.assertFalse(states["b"]["exhausted"])
    def test_both_exhausted_defers_and_temporary_does_not_mark_exhausted(self):
        pool=[("a","token-a"),("b","token-b")]
        states={a:{"exhausted":False,"attempts":0} for a,_ in pool}
        def exhausted(a,t):raise RuntimeError("Cloudflare reference-image API HTTP 429; 3036")
        with self.assertRaises(w.DraftDeferred):
            w.request_with_fallback(pool,states.__getitem__,exhausted,lambda:None,lambda:None,lambda:None)
        self.assertTrue(all(x["exhausted"] for x in states.values()))
        states={a:{"exhausted":False,"attempts":0} for a,_ in pool}
        def temporary(a,t):raise RuntimeError("Cloudflare reference-image API HTTP 503")
        with self.assertRaises(w.DraftDeferred):
            w.request_with_fallback(pool,states.__getitem__,temporary,lambda:None,lambda:None,lambda:None)
        self.assertTrue(all(not x["exhausted"] and x["attempts"]==2 for x in states.values()))


    def test_reference_bank_partition_preserves_legacy_plans(self):
        import sys
        from types import SimpleNamespace
        old=lambda variant: iter([{"id":"legacy-"+variant,"text":"unchanged"}])
        catalog=SimpleNamespace(premises=old,RULES="Original rules")
        with patch.dict(sys.modules,{"pdf_ancient_topics":catalog}):
            self.assertEqual(w.install_history_reference_bank(Path(__file__).with_name("history_reference_bank.json")),100)
            a=list(catalog.premises("v1"))
            b=list(catalog.premises("v2"))
            self.assertEqual(a[0],{"id":"legacy-v1","text":"unchanged"})
            self.assertEqual(b[0],{"id":"legacy-v2","text":"unchanged"})
            self.assertEqual(len(a),51)
            self.assertEqual(len(b),51)
            self.assertFalse({r["id"] for r in a}&{r["id"] for r in b})
            self.assertEqual(len({r["topic"] for r in a[1:]+b[1:]}),100)
            self.assertIn("hypothetical",catalog.RULES)
            self.assertTrue(all(r["source_urls"] for r in a[1:]+b[1:]))
            self.assertEqual(list(catalog.premises("v1")),a)
    def test_reference_bank_rejects_duplicate_or_missing_rows(self):
        import json
        import sys
        import tempfile
        from types import SimpleNamespace
        catalog=SimpleNamespace(premises=lambda variant: iter([]),RULES="")
        bank=json.loads(Path(__file__).with_name("history_reference_bank.json").read_text())
        bank["entries"][1]=dict(bank["entries"][0])
        with tempfile.TemporaryDirectory() as folder:
            p=Path(folder)/"invalid.json"
            p.write_text(json.dumps(bank))
            with patch.dict(sys.modules,{"pdf_ancient_topics":catalog}):
                with self.assertRaises(RuntimeError):
                    w.install_history_reference_bank(p)
    def test_reference_bank_present_in_nightly_runtime(self):
        runner=Path(w.__file__).read_text()
        self.assertIn("if not daily_life.enabled()",runner)
        self.assertIn("from ancient_human_life import premises",runner)
        self.assertNotIn('install_history_reference_bank(Path(__file__)',runner)

    def test_recovery_trigger_is_scoped(self):
        workflow=(Path(w.__file__).parent.parent/".github/workflows/dec11-ancient-life-private-drafts.yml").read_text()
        self.assertIn("paths: ['ops/dec11-ancient-life-private-wave.json'",workflow)
        self.assertIn('Path("ops/dec11-ancient-life-private-wave.json")',workflow)
        self.assertIn("requested != json.loads(sys.argv[1])",workflow)

    def test_preflight_rejects_unsupported_narration(self):
        import sys
        from types import SimpleNamespace
        class ReviewRequired(ValueError):pass
        brief={"catalog_id":"ref"}
        scripts={"en":{"title":"An ancient street","beats":[{"narration":"Ancient people used elevators."}]}}
        source={"id":"ref","text":"Ancient apartments had stairs."}
        with patch.dict(sys.modules,{"production_policy":SimpleNamespace(ReviewRequired=ReviewRequired)}):
            with self.assertRaises(ReviewRequired):
                w.preflight_claims("es",brief,scripts,source,lambda *a:{"pass":False,"issues":["unsupported"]})
            with self.assertRaises(ReviewRequired):
                w.preflight_claims("es",brief,scripts,source,lambda *a:{"pass":True,"issues":["unsupported"]})
            scripts["en"]["beats"][0]["narration"]="Ancient apartments had stairs."
            w.preflight_claims("es",brief,scripts,source,lambda *a:{"pass":True,"issues":[]})
            with self.assertRaises(ReviewRequired):
                w.preflight_claims("es",brief,scripts,{},lambda *a:{"pass":True,"issues":[]})

    def test_preflight_uses_structured_response_and_cutoff(self):
        source=Path(w.__file__).read_text()
        self.assertIn('schema={"type":"OBJECT","properties":{"pass":{"type":"BOOLEAN"}',source)
        self.assertIn('base.before_cutoff(180)\n            preflight_claims',source)
