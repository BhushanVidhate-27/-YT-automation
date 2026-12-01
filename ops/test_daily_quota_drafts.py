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
    def test_parallel_accounts(self):
        with patch.dict(os.environ,{"CF_ACCOUNT_EN":"a"*32,"CF_ACCOUNT_HI":"b"*32,"DRIVE_ROOT_EN":"x","DRIVE_ROOT_HI":"y"}):
            w.verify_distinct()
        with patch.dict(os.environ,{"CF_ACCOUNT_EN":"a"*32,"CF_ACCOUNT_HI":"A"*32,"DRIVE_ROOT_EN":"x","DRIVE_ROOT_HI":"y"}):
            with self.assertRaises(RuntimeError):w.verify_distinct()
    def test_cutoff_and_stale(self):
        slot=dt.datetime(2026,11,30,22,30,tzinfo=w.UTC)
        marker={"utc_day":"2026-11-30","slot":"2026-11-30T22:30:00Z"}
        _,cutoff=w.window(marker,slot)
        self.assertEqual(cutoff,slot+dt.timedelta(hours=1))
        with self.assertRaises(RuntimeError):w.window(marker,cutoff)
        with self.assertRaises(RuntimeError):w.window(marker,slot+dt.timedelta(minutes=21))
    def test_budget(self):
        now=dt.datetime(2026,11,30,22,30,tzinfo=w.UTC)
        cutoff=now+dt.timedelta(hours=1)
        self.assertFalse(w.plan(9000,now,cutoff)["start"])
        self.assertTrue(w.plan(8000,now,cutoff)["start"])
        self.assertEqual(w.plan(0,now,cutoff)["calls"],18)
        self.assertFalse(w.plan(6000,now,cutoff+dt.timedelta(hours=8))["start"])

    def test_provider_error_does_not_confuse_capacity_with_quota(self):
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429; 3036")), "exhausted")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429; 3040")), "temporary")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 429")), "temporary")
        self.assertEqual(w.provider_error(RuntimeError("Cloudflare reference-image API HTTP 403")), "other")
    def test_analytics_optional(self):
        from unittest.mock import Mock
        quota=Mock()
        quota.usage.side_effect=ValueError("analytics access denied")
        self.assertIsNone(w.optional_usage(quota,"account","token"))
        quota.usage.side_effect=None
        quota.usage.return_value=1234
        self.assertEqual(w.optional_usage(quota,"account","token"),1234)

    def test_daily_per_account_ceiling_with_and_without_analytics(self):
        self.assertEqual(w.remaining_calls({'attempted_neurons':9490}),0)
        self.assertEqual(w.remaining_calls({'attempted_neurons':260,'baseline':9000}),1)
        self.assertEqual(w.remaining_calls({'attempted_neurons':0,'measured_used':9500}),0)
        self.assertEqual(w.remaining_calls({'attempted_neurons':0}),73)
